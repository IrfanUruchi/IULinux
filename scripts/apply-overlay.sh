#!/usr/bin/env bash
set -Eeuo pipefail

trap 'echo "[IULinux] ERROR: overlay application failed at line ${LINENO}" >&2' ERR

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOTFS_DIR="${PROJECT_ROOT}/build/rootfs"
OVERLAY_DIR="${PROJECT_ROOT}/overlay"

if [[ ! -d "${ROOTFS_DIR}" ]]; then
    echo "[IULinux] Rootfs does not exist: ${ROOTFS_DIR}" >&2
    echo "[IULinux] Run ./scripts/bootstrap-rootfs.sh first." >&2
    exit 1
fi

if [[ ! -d "${OVERLAY_DIR}" ]]; then
    echo "[IULinux] Overlay directory missing: ${OVERLAY_DIR}" >&2
    exit 1
fi

python3 -B "${PROJECT_ROOT}/scripts/check-build-residue.py"
python3 -B "${PROJECT_ROOT}/scripts/check-desktop-deployment.py"

sudo -v

# Package ownership wins even when an identical legacy source mirror remains.
# Do not start rsync unless the installed package versions, files and owners
# are verified against the source inventory.
exclude_file="$(mktemp)"
trap 'rm -f -- "${exclude_file}"' EXIT
sudo python3 -B "${PROJECT_ROOT}/scripts/check-package-ownership.py" \
    --overlay-excludes > "${exclude_file}"

echo "============================================"
echo " IULinux overlay"
echo "============================================"
echo "Source: ${OVERLAY_DIR}"
echo "Target: ${ROOTFS_DIR}"
echo

# Preserve upstream Ubuntu identity for debugging and provenance.
sudo mkdir -p "${ROOTFS_DIR}/usr/lib/iulinux"

if [[ -f "${ROOTFS_DIR}/usr/lib/os-release" ]] &&
   [[ ! -f "${ROOTFS_DIR}/usr/lib/iulinux/upstream-os-release" ]]; then
    sudo cp \
        "${ROOTFS_DIR}/usr/lib/os-release" \
        "${ROOTFS_DIR}/usr/lib/iulinux/upstream-os-release"
fi

echo "[IULinux] Applying filesystem overlay..."

sudo rsync \
    -aH \
    --exclude-from="${exclude_file}" \
    --exclude='/usr/lib/iulinux/settings/' \
    --exclude='/usr/lib/iulinux/appstore/' \
    --exclude='/usr/lib/iulinux/iulinux-firmware-status' \
    --exclude='/usr/bin/iulinux-settings' \
    --exclude='/usr/bin/iulinux-app-store' \
    --exclude='/usr/share/applications/com.iulinux.Settings.desktop' \
    --exclude='/usr/share/applications/com.iulinux.AppStore.desktop' \
    --exclude='/etc/iulinux/power-automation.json' \
    --exclude='/etc/sddm.conf.d/30-iulinux-wayland.conf' \
    --exclude='.gitkeep' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.pyo' \
    --chmod=go-w \
    --chown=root:root \
    "${OVERLAY_DIR}/" \
    "${ROOTFS_DIR}/"


# Optional profile definitions are owned by iulinux-desktop. Never copy
# the historical development mirror over the installed package payload.
echo "[IULinux] Using package-managed optional profiles."

# Ensure KDE can traverse standard XDG application directories.
sudo chmod 0755 "${ROOTFS_DIR}/usr/local" "${ROOTFS_DIR}/usr/local/share"

# Netplan configuration must not be world-readable.
if [[ -d "${ROOTFS_DIR}/etc/netplan" ]]; then
    sudo find "${ROOTFS_DIR}/etc/netplan" \
        -type f \
        \( -name '*.yaml' -o -name '*.yml' \) \
        -exec chmod 0600 {} +
fi

# Ubuntu normally exposes /etc/os-release through /usr/lib/os-release.
# Re-establish that relationship explicitly.
sudo rm -f "${ROOTFS_DIR}/etc/os-release"
sudo ln -s ../usr/lib/os-release "${ROOTFS_DIR}/etc/os-release"

echo
# Provision a private-to-write config directory for newly created accounts.
# This targets only the offline skeleton, not any installed user home.
skel="${ROOTFS_DIR}/etc/skel"
if [[ ! -d "${skel}" || -L "${skel}" || -L "${skel}/.config" ]]; then
    echo "[FAIL] Unsafe or missing rootfs skeleton directory" >&2
    exit 1
fi
sudo install -d -o root -g root -m 0755 "${skel}/.config"

echo "[IULinux] Overlay applied successfully."
