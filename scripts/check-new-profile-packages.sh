#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
ROOTFS="$PWD/build/rootfs"
[[ -d "$ROOTFS" ]] || { echo '[STOP] Build rootfs unavailable' >&2; exit 2; }
missing=0
for id in hermes-agent android-security-research penetration-testing gaming-emulation; do
    echo "=== $id ==="
    while IFS= read -r pkg; do
        case "$pkg" in ''|'#'*) continue ;; esac
        candidate="$(sudo chroot "$ROOTFS" apt-cache policy "$pkg" | awk '/Candidate:/{print $2;exit}')"
        if [[ -z "$candidate" || "$candidate" == '(none)' ]]; then
            echo "[UNAVAILABLE] $pkg"
            missing=1
        else
            printf '[PASS] %-30s %s\n' "$pkg" "$candidate"
        fi
    done < "profiles/$id/packages.list"
done
if ((missing)); then
    echo '[STOP] Not all optional packages are available from configured repositories.' >&2
    echo '[INFO] Review missing packages before installing these profiles.' >&2
    exit 1
fi
echo '[PASS] All APT profile package candidates exist. No packages installed.'
echo '[INFO] Gaming emulation: DOSBox Staging and PPSSPP are separate optional user-approved Flatpak installs.'
echo '[INFO] This checker does not validate third-party Flatpak remotes or apps.'
