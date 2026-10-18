#!/usr/bin/env bash
set -Eeuo pipefail

trap 'echo "[IULinux] ERROR: Installer framework installation failed at line ${LINENO}" >&2' ERR

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOTFS_DIR="${PROJECT_ROOT}/build/rootfs"
CHROOT_RUN="${PROJECT_ROOT}/scripts/chroot-run-efi-isolated.sh"
PACKAGE_LIST="${PROJECT_ROOT}/packages/installer.list"
SIGNED_LIST="${PROJECT_ROOT}/packages/installer-secureboot.list"

[[ -d "${ROOTFS_DIR}" ]] || {
    echo "[IULinux] Rootfs missing." >&2
    exit 1
}

[[ -f "${SIGNED_LIST}" ]] || {
    echo "[IULinux] Signed installer package list missing." >&2
    exit 1
}

[[ -x "${CHROOT_RUN}" ]] || {
    echo "[IULinux] Isolated installer chroot runner missing or not executable." >&2
    exit 1
}

[[ -f "${PACKAGE_LIST}" ]] || {
    echo "[IULinux] Installer package list missing." >&2
    exit 1
}

mapfile -t PACKAGES < <(
    sed \
        -e 's/#.*//' \
        -e '/^[[:space:]]*$/d' \
        "${PACKAGE_LIST}" "${SIGNED_LIST}"
)

((${#PACKAGES[@]} > 0)) || {
    echo "[IULinux] Installer package list is empty." >&2
    exit 1
}

sudo -v

echo "============================================"
echo " IULinux installer framework"
echo "============================================"
echo "Packages: ${#PACKAGES[@]}"
echo

echo "[IULinux] Updating package metadata..."
"${CHROOT_RUN}" apt-get update

echo
echo "[IULinux] Validating package availability..."

for package in "${PACKAGES[@]}"; do
    candidate="$(
        "${CHROOT_RUN}" apt-cache policy "${package}" |
            awk '/Candidate:/ {print $2; exit}'
    )"

    if [[ -z "${candidate}" || "${candidate}" == "(none)" ]]; then
        echo "[IULinux] No candidate for ${package}" >&2
        exit 1
    fi

    printf '  %-28s %s\n' "${package}" "${candidate}"
done

echo
echo "[IULinux] Installing Calamares and Ubuntu signed boot packages in isolated chroot..."

"${CHROOT_RUN}" \
    /usr/bin/env \
    DEBIAN_FRONTEND=noninteractive \
    apt-get install \
        -y \
        --no-install-recommends \
        "${PACKAGES[@]}"

echo
echo "[IULinux] Verifying installed signed boot packages..."
for package in shim-signed grub-efi-amd64-signed grub-efi-amd64; do
    installed="$("${CHROOT_RUN}" dpkg-query -W -f='${db:Status-Abbrev}' "$package")"
    if [[ "$installed" != "ii " ]]; then
        echo "[FAIL] $package is not configured: $installed" >&2
        exit 1
    fi
    echo "[PASS] $package installed"
done

echo
# Verify signatures in Ubuntu-provided EFI binaries, not just dpkg status.
# This checks the package payload; the installed ESP is validated after a
# disposable Calamares installation (the build has no EFI target disk).
for signed_efi in \
    /usr/lib/shim/shimx64.efi.signed.latest \
    /usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed; do
    if ! "${CHROOT_RUN}" /usr/bin/sbverify --list "$signed_efi" \
        | grep -Eq '^signature [0-9]+'; then
        echo "[FAIL] Missing valid signature table: $signed_efi" >&2
        exit 1
    fi
    echo "[PASS] Signature table present: $signed_efi"
done

echo
echo "[IULinux] Removing generic Calamares launcher..."

"${CHROOT_RUN}" rm -f     /usr/share/applications/calamares.desktop

echo
echo "[IULinux] Cleaning package cache..."
"${CHROOT_RUN}" apt-get clean

echo
echo "[IULinux] Re-applying distro overlay..."
"${PROJECT_ROOT}/scripts/apply-overlay.sh"

echo
echo "============================================"
echo " IULinux installer framework COMPLETE"
echo "============================================"

"${CHROOT_RUN}" \
    dpkg-query \
    -W \
    -f='${Package}\t${Version}\n' \
    calamares
