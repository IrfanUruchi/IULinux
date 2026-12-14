#!/usr/bin/env bash
# Offline build operations. Keep the builder's EFI/NVRAM and block
# devices out of the target chroot. No host mount propagation.
set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOTFS_DIR="${PROJECT_ROOT}/build/rootfs"

(($# > 0)) || { echo "Usage: $0 <command> [args...]" >&2; exit 2; }
[[ -d "$ROOTFS_DIR" && ! -L "$ROOTFS_DIR" ]] || {
    echo "[FAIL] Missing or symlinked rootfs" >&2; exit 1;
}
command -v unshare >/dev/null || {
    echo "[FAIL] util-linux unshare is required; aborting" >&2; exit 1;
}

# Do not run against an already mounted or exposed chroot. No host ESP.
for point in dev proc sys run boot/efi; do
    if [[ -L "${ROOTFS_DIR}/${point}" ]]; then
        echo "[FAIL] Symlinked ${ROOTFS_DIR}/${point}; refusing" >&2
        exit 1
    fi
    if mountpoint -q "${ROOTFS_DIR}/${point}"; then
        echo "[FAIL] Mounted ${ROOTFS_DIR}/${point}; refusing EFI-sensitive operation" >&2
        exit 1
    fi
done

sudo -v

# All mounts occur in a NEW PRIVATE MOUNT namespace. No host /dev, /sys,
# /run or efivarfs is passed in. A separate PID namespace also keeps /proc
# bounded to this operation. If namespace creation is unavailable, fail shut.
sudo unshare --mount --pid --fork --propagation private -- \
    /bin/bash -Eeuo pipefail -c '
ROOTFS_DIR="$1"; shift
mount --make-rprivate /

mkdir -p "$ROOTFS_DIR"/{dev,proc,sys,run}
mount -t tmpfs -o mode=0755,nosuid tmpfs "$ROOTFS_DIR/dev"
mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs "$ROOTFS_DIR/sys"
mount -t tmpfs -o mode=0755,nosuid,nodev tmpfs "$ROOTFS_DIR/run"
mount -t proc -o nosuid,nodev,noexec proc "$ROOTFS_DIR/proc"

# Minimal pseudo-devices only: no disks or firmware character devices.
for spec in "null 1 3" "zero 1 5" "random 1 8" "urandom 1 9" "tty 5 0"; do
    read -r name major minor <<<"$spec"
    mknod -m 0666 "$ROOTFS_DIR/dev/$name" c "$major" "$minor"
done
mkdir -p "$ROOTFS_DIR/dev/pts" "$ROOTFS_DIR/dev/shm"
chmod 1777 "$ROOTFS_DIR/dev/shm"
mount -t devpts -o newinstance,ptmxmode=0666,mode=0620 \
    devpts "$ROOTFS_DIR/dev/pts"
ln -s pts/ptmx "$ROOTFS_DIR/dev/ptmx"
ln -s /proc/self/fd "$ROOTFS_DIR/dev/fd"
ln -s /proc/self/fd/0 "$ROOTFS_DIR/dev/stdin"
ln -s /proc/self/fd/1 "$ROOTFS_DIR/dev/stdout"
ln -s /proc/self/fd/2 "$ROOTFS_DIR/dev/stderr"

# Ubuntu rootfs often uses /etc/resolv.conf -> /run/systemd/resolve/...
# Supply DNS data in the ephemeral /run mount without exposing host /run.
if [[ -L "$ROOTFS_DIR/etc/resolv.conf" ]]; then
    resolv_link="$(readlink "$ROOTFS_DIR/etc/resolv.conf")"
    if [[ "$resolv_link" == /run/systemd/resolve/resolv.conf ||
          "$resolv_link" == /run/systemd/resolve/stub-resolv.conf ]]; then
        mkdir -p "$ROOTFS_DIR/run/systemd/resolve"
        cp -L /etc/resolv.conf "$ROOTFS_DIR$resolv_link"
    elif [[ "$resolv_link" == /run/* ]]; then
        echo "[FAIL] Unrecognized rootfs DNS symlink: $resolv_link" >&2
        exit 1
    fi
fi

# Fail closed if firmware support becomes visible in the build root.
if [[ -e "$ROOTFS_DIR/sys/firmware/efi/efivars" ||
      -e "$ROOTFS_DIR/boot/efi/EFI" ]]; then
    echo "[FAIL] EFI interface exposed to build chroot" >&2
    exit 1
fi

# Prevent service starts during offline package configuration. Build stages
# that already supply policy-rc.d retain responsibility for that file.
policy="$ROOTFS_DIR/usr/sbin/policy-rc.d"
if [[ -L "$policy" ]]; then
    echo "[FAIL] Symlinked policy-rc.d; refusing" >&2
    exit 1
fi
if [[ ! -e "$policy" ]]; then
    (umask 022; set -o noclobber; printf "#!/bin/sh\nexit 101\n" > "$policy")
    trap '\''rm -f -- "$policy"'\'' EXIT
    chmod 0755 "$policy"
fi

chroot "$ROOTFS_DIR" /usr/bin/env \
    IULINUX_OFFLINE_BUILD=1 \
    HOME=/root LANG=C.UTF-8 LC_ALL=C.UTF-8 \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    "$@"
' _ "$ROOTFS_DIR" "$@"
