#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOTFS_DIR="${PROJECT_ROOT}/build/rootfs"

MODE="${1:-}"

case "${MODE}" in
    --plan|--clean)
        CORE_STAGE="install-iulinux-core.sh"
        CORE_SOURCE="published signed archive"
        ;;
    --plan-local|--clean-local)
        CORE_STAGE="sync-local-packages.sh"
        CORE_SOURCE="local package sources"
        ;;
    *)
        cat <<USAGE
Usage:
  $0 --plan
  $0 --plan-local
  $0 --clean
  $0 --clean-local

--plan         Show the published-package rootfs pipeline.
--plan-local   Show the local-development rootfs pipeline.
--clean        Rebuild using the signed published IULinux archive.
--clean-local  Rebuild using the current local IULinux package sources.
USAGE
        exit 2
        ;;
esac

STAGES=(
    bootstrap-rootfs.sh
    install-base-system.sh
    "${CORE_STAGE}"
    install-desktop.sh
    # Specialized workstation stages are opt-in, not part of Core.
    install-gpu-base.sh
    install-brave.sh
    install-onlyoffice.sh
    install-live-system.sh
    install-installer.sh
    apply-overlay.sh
)

show_plan()
{
    echo "============================================"
    echo " IULinux rootfs build pipeline"
    echo "============================================"
    echo "Core source: ${CORE_SOURCE}"
    echo

    for stage in "${STAGES[@]}"; do
        echo " -> ${stage}"
    done
}

if [[ "${MODE}" == "--plan" ||
      "${MODE}" == "--plan-local" ]]; then
    show_plan
    exit 0
fi

python3 -B "${PROJECT_ROOT}/scripts/check-desktop-deployment.py"

# Safety: never remove anything except the canonical rootfs.
EXPECTED="${PROJECT_ROOT}/build/rootfs"

[[ "${ROOTFS_DIR}" == "${EXPECTED}" ]] || {
    echo "[FAIL] Unexpected rootfs path: ${ROOTFS_DIR}" >&2
    exit 1
}

echo "============================================"
echo " IULinux CLEAN ROOTFS BUILD"
echo "============================================"
echo "Target: ${ROOTFS_DIR}"
echo

# Preserve the previous image. Reject symlinks and any mount inside the
# build tree, including nested mounts not at the four usual mountpoints.
[[ ! -L "${ROOTFS_DIR}" ]] || {
    echo "[FAIL] Symlinked rootfs; refusing rebuild." >&2
    exit 1
}
if [[ -e "${ROOTFS_DIR}" && ! -d "${ROOTFS_DIR}" ]]; then
    echo "[FAIL] Rootfs path is not a directory." >&2
    exit 1
fi
python3 -B - "${ROOTFS_DIR}" <<'PY_MOUNTS'
import os, re, sys
root = os.path.realpath(sys.argv[1])
with open('/proc/self/mountinfo') as f:
    for line in f:
        target = re.sub(r'\\([0-7]{3})', lambda m: chr(int(m[1], 8)), line.split()[4])
        if target == root or target.startswith(root + '/'):
            sys.exit('[FAIL] Mounted build path: ' + target)
PY_MOUNTS

if [[ -d "${ROOTFS_DIR}" ]]; then
    backup="${ROOTFS_DIR}.previous.$(date -u +%Y%m%dT%H%M%S).$$"
    [[ ! -e "$backup" && ! -L "$backup" ]] || exit 1
    sudo mv -T -- "${ROOTFS_DIR}" "$backup"
    echo "[IULinux] Preserved previous rootfs: $backup"
fi

run_stage()
{
    local stage="$1"

    echo
    echo "============================================"
    echo " STAGE: ${stage}"
    echo "============================================"

    "${PROJECT_ROOT}/scripts/${stage}"
}

for stage in "${STAGES[@]}"; do
    run_stage "${stage}"
done

# Fresh images opt in to automatic installation only after administrator approval.
sudo python3 -B "${PROJECT_ROOT}/scripts/check-desktop-deployment.py" --initialize-manual
sudo python3 -B "${PROJECT_ROOT}/scripts/check-package-ownership.py" --rootfs
"${PROJECT_ROOT}/tests/test-package-consistency.sh"
sudo python3 -B "${PROJECT_ROOT}/scripts/check-default-image.py"

echo
echo "============================================"
echo " IULinux ROOTFS COMPLETE"
echo "============================================"
