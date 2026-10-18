#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

ROOTFS="${PROJECT_ROOT}/build/rootfs"
PROFILE_ROOT="${ROOTFS}/usr/share/iulinux/profiles/video-editing"

fail()
{
    echo "[FAIL] IULinux Video Editing profile: $*" >&2
    exit 1
}

[[ -f "${PROFILE_ROOT}/profile.conf" ]] ||
    fail "profile manifest missing"

[[ -f "${PROFILE_ROOT}/packages.list" ]] ||
    fail "package manifest missing"

grep -qF 'PROFILE_CATEGORY="media-creation"' \
    "${PROFILE_ROOT}/profile.conf" ||
    fail "media category metadata missing"

grep -qxF 'kdenlive' \
    "${PROFILE_ROOT}/packages.list" ||
    fail "Kdenlive missing"

grep -qxF 'frei0r-plugins' \
    "${PROFILE_ROOT}/packages.list" ||
    fail "video effects package missing"

for split_pkg in \
    handbrake \
    ffmpeg \
    mediainfo
do
    if grep -qxF "${split_pkg}" \
        "${PROFILE_ROOT}/packages.list"
    then
        fail "${split_pkg} should be provided by a focused profile"
    fi
done

plan_output="$(
    "${PROJECT_ROOT}/scripts/chroot-run.sh" \
        iulinux-profile plan video-editing
)"

grep -qF 'kdenlive' <<<"${plan_output}" ||
    fail "Kdenlive missing from plan"

grep -qF 'frei0r-plugins' <<<"${plan_output}" ||
    fail "effects package missing from plan"

status_output="$(
    "${PROJECT_ROOT}/scripts/chroot-run.sh" \
        iulinux-profile status video-editing
)"

grep -q 'not installed' <<<"${status_output}" ||
    fail "Video Editing unexpectedly installed in clean rootfs"

echo "[PASS] IULinux Video Editing profile"
