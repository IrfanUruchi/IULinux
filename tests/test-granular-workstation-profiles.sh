#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

ROOTFS="${PROJECT_ROOT}/build/rootfs"

fail()
{
    echo "[FAIL] IULinux granular profiles: $*" >&2
    exit 1
}

declare -A EXPECTED_PACKAGE

EXPECTED_PACKAGE["cad-2d"]="librecad"
EXPECTED_PACKAGE["parametric-design"]="openscad"
EXPECTED_PACKAGE["interior-space-planning"]="sweethome3d"
EXPECTED_PACKAGE["3d-design-rendering"]="blender"

EXPECTED_PACKAGE["vector-graphics"]="inkscape"
EXPECTED_PACKAGE["image-editing"]="gimp"
EXPECTED_PACKAGE["digital-painting"]="krita"
EXPECTED_PACKAGE["publishing"]="scribus"

EXPECTED_PACKAGE["media-tools"]="ffmpeg"
EXPECTED_PACKAGE["video-transcoding"]="handbrake"
EXPECTED_PACKAGE["photography"]="darktable"
EXPECTED_PACKAGE["audio-editing"]="audacity"

for id in \
    cad-2d \
    parametric-design \
    interior-space-planning \
    3d-design-rendering \
    vector-graphics \
    image-editing \
    digital-painting \
    publishing \
    media-tools \
    video-transcoding \
    photography \
    audio-editing
do
    profile="${ROOTFS}/usr/share/iulinux/profiles/${id}"

    [[ -f "${profile}/profile.conf" ]] ||
        fail "manifest missing: ${id}"

    [[ -f "${profile}/packages.list" ]] ||
        fail "package list missing: ${id}"

    expected="${EXPECTED_PACKAGE[$id]}"

    grep -qxF "${expected}" \
        "${profile}/packages.list" ||
        fail "${id} missing expected package ${expected}"

    plan="$(
        "${PROJECT_ROOT}/scripts/chroot-run.sh" \
            iulinux-profile plan "${id}"
    )"

    grep -qF "${expected}" <<<"${plan}" ||
        fail "${id} plan missing ${expected}"

    status="$(
        "${PROJECT_ROOT}/scripts/chroot-run.sh" \
            iulinux-profile status "${id}"
    )"

    grep -q 'not installed' <<<"${status}" ||
        fail "${id} unexpectedly installed in clean rootfs"
done

grep -qF 'PROFILE_HIDDEN="true"' \
    "${ROOTFS}/usr/share/iulinux/profiles/creative/profile.conf" ||
    fail "legacy Creative profile is not hidden from new Settings users"

echo "[PASS] IULinux granular workstation profiles"
