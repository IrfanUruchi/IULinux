#!/usr/bin/env bash
# IULinux — experimental current-rootfs Secure Boot live ISO builder.
# This intentionally does NOT install bootloader packages or write EFI/NVRAM.
# Requires the immutable, previously boot-tested V4 image as a temporary template.
set -Eeuo pipefail

PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT"
BUILD="$PROJECT/build"
ROOT="$BUILD/rootfs"
FROZEN="$BUILD/IULinux-0.1-dev-amd64.iso"
CANDIDATE="$BUILD/IULinux-0.1-dev-amd64-secureboot-candidate.iso"
V4="$BUILD/IULinux-0.1-dev-amd64-secureboot-handoff-v4.iso"
OUTPUT="$BUILD/IULinux-0.2-beta1-amd64.iso"

fail() { printf '[STOP] %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "Missing tool: $1"; }

printf '\n=== IULINUX: CURRENT SECURE BOOT LIVE ISO (EXPERIMENTAL) ===\n'
for tool in xorriso sgdisk mksquashfs unsquashfs sbverify rsync \
            sha256sum cmp dd awk grep find stat mktemp; do need "$tool"; done

[[ -d "$ROOT" && ! -L "$ROOT" && ! -L "$BUILD" ]] || fail 'Current build/rootfs does not exist'
[[ -d "$ROOT/usr/share/iulinux/profiles" ]] || fail 'No profile definitions in rootfs'
[[ -f "$PROJECT/config/grub.cfg" ]] || fail 'Missing source GRUB menu'
[[ -f "$PROJECT/branding/grub/iulinux-grub-background.png" ]] || fail 'Missing GRUB background'
[[ ! -e "$OUTPUT" && ! -L "$OUTPUT" ]] || fail "Output already exists: $OUTPUT"
[[ ! -e "$OUTPUT.sha256" && ! -L "$OUTPUT.sha256" ]] || fail "Checksum output already exists: $OUTPUT.sha256"

sudo python3 -B "$PROJECT/scripts/check-desktop-deployment.py" --rootfs
sudo python3 -B "${PROJECT}/scripts/check-package-ownership.py" --rootfs
"$PROJECT/tests/test-package-consistency.sh"

printf '\n=== 1. VERIFY ALL IMMUTABLE REFERENCES ===\n'
check_reference() {
    local path="$1" digest="$2"
    printf '%s  %s\n' "$digest" "$path" | sha256sum -c -
}
check_reference "$FROZEN" '971af64395dd46375627705e0815886af99ec2aa2e02f5461ee9203d63662d38'
check_reference "$CANDIDATE" '004c132043216edd25a49c2865ec005aa24c0333b70e16a03a34049b3868d5fc'
check_reference "$V4" '3c52621e3df9f35e88e30b17a00096146732c26341b73ca9907c589369aa9cdd'

for mp in proc sys dev run; do
    mountpoint -q "$ROOT/$mp" && fail "Rootfs pseudo-filesystem still mounted: $mp"
done

# Only make temporary files beneath build; never write to a protected artifact.
TMP="$(mktemp -d "$BUILD/.sb-current.XXXXXXXX")"
cleanup() {
    local rc=$?
    trap - EXIT
    # Only delete the generated temp dir; it may contain files owned by root.
    sudo rm -rf -- "$TMP" || printf '[WARN] Cleanup required: %s\n' "$TMP" >&2
    exit "$rc"
}
trap cleanup EXIT
TREE="$TMP/tree"
WORK="$TMP/current.iso"
mkdir -p "$TREE"

printf '\n=== 2. CONFIRM OVERLAY SYNC (NO MODIFICATION) ===\n'
sudo python3 -B "$PROJECT/scripts/check-package-ownership.py" --overlay-excludes > "$TMP/package-excludes.txt"
sudo rsync -rlcn \
    --exclude-from="$TMP/package-excludes.txt" \
    --exclude='.gitkeep' \
    --exclude='__pycache__/' \
    --exclude='*.pyc' \
    --out-format='%n' \
    "$PROJECT/overlay/" "$ROOT/" \
    > "$TMP/overlay-differences.txt"
if [[ -s "$TMP/overlay-differences.txt" ]]; then
    head -50 "$TMP/overlay-differences.txt"
    fail 'Overlay has files that are not synchronized with rootfs'
fi
printf '[PASS] Overlay files synchronized\n'

printf '\n=== 3. EXTRACT TRUSTED V4 BOOT TEMPLATE ===\n'
if ! xorriso -osirrox on -indev "$V4" -extract / "$TREE" \
        > "$TMP/extract.log" 2>&1; then
    tail -60 "$TMP/extract.log"
    fail 'Could not extract V4 boot template'
fi
chmod -R u+rwX "$TREE"
for file in efi.img EFI/ubuntu/grub.cfg EFI/BOOT/grub.cfg \
            boot/grub/i386-pc/eltorito.img boot/grub/grub.cfg; do
    [[ -s "$TREE/$file" ]] || fail "V4 template asset missing: $file"
done
[[ "$(stat -c%s "$TREE/efi.img")" -eq 8388608 ]] || fail 'ESP is not exactly 8 MiB'
cmp "$TREE/EFI/ubuntu/grub.cfg" "$TREE/EFI/BOOT/grub.cfg"

# Ensure the live GRUB menu and brand assets follow current project sources.
cp "$PROJECT/config/grub.cfg" "$TREE/boot/grub/grub.cfg"
cp "$PROJECT/branding/grub/iulinux-grub-background.png" \
   "$TREE/boot/grub/iulinux-grub-background.png"

printf '\n=== 4. STAGE CURRENT SIGNED KERNEL AND INITRAMFS ===\n'
sudo cp -L "$ROOT/boot/vmlinuz" "$TREE/casper/vmlinuz"
sudo cp -L "$ROOT/boot/initrd.img" "$TREE/casper/initrd"
sudo chown "$(id -u):$(id -g)" "$TREE/casper/vmlinuz" "$TREE/casper/initrd"
chmod 0644 "$TREE/casper/vmlinuz" "$TREE/casper/initrd"
sbverify --list "$TREE/casper/vmlinuz" > "$TMP/kernel-signature.txt"
grep -Fq 'Canonical' "$TMP/kernel-signature.txt" || fail 'Kernel Canonical signature not found'
printf '[PASS] Current kernel signed; current initramfs staged\n'

printf '\n=== 5. BUILD CURRENT LIVE ROOTFS SQUASHFS ===\n'
rm -f "$TREE/casper/filesystem.squashfs"
if ! sudo mksquashfs "$ROOT" "$TREE/casper/filesystem.squashfs" \
    -noappend -comp zstd -Xcompression-level 15 -b 1M -wildcards \
    -e 'boot/*' 'var/cache/apt/archives/*' 'var/lib/apt/lists/*' \
       'var/log/*' 'tmp/*' 'var/tmp/*' \
       > "$TMP/squashfs.log" 2>&1; then
    tail -60 "$TMP/squashfs.log"
    fail 'SquashFS creation failed'
fi
sudo chown "$(id -u):$(id -g)" "$TREE/casper/filesystem.squashfs"
[[ -s "$TREE/casper/filesystem.squashfs" ]] || fail 'Empty SquashFS'

printf '\n=== 6. VERIFY CURRENT SETTINGS AND PROFILES IN SQUASHFS ===\n'
for file in \
    usr/lib/iulinux/settings/main.py \
    usr/lib/iulinux/settings/Main.qml \
    usr/share/iulinux/profiles/ai/profile.conf \
    usr/share/iulinux/profiles/gaming/profile.conf \
    usr/share/iulinux/profiles/video-editing/profile.conf; do
    [[ -f "$ROOT/$file" ]] || fail "Current rootfs file missing: $file"
    unsquashfs -cat "$TREE/casper/filesystem.squashfs" "$file" | \
        cmp - "$ROOT/$file" || fail "SquashFS content mismatch: $file"
    printf '[PASS] %s\n' "$file"
done

printf '\n=== 7. REBUILD LIVE MANIFEST AND CHECKSUMS ===\n'
sudo chroot "$ROOT" dpkg-query -W -f='${Package} ${Version}\n' | \
    sort > "$TREE/casper/filesystem.manifest"
sudo du -sx --block-size=1 "$ROOT" | awk '{print $1}' \
    > "$TREE/casper/filesystem.size"
# The El Torito catalog is regenerated during ISO construction; exclude it.
mkdir -p "$TREE/.disk"
printf '%s\n' 'IULinux 0.2 Beta 1 amd64 Live' > "$TREE/.disk/info"
rm -f "$TREE/md5sum.txt" "$TREE/boot.catalog"
(
    cd "$TREE"
    find . -type f ! -name md5sum.txt ! -name boot.catalog -print0 | \
        sort -z | xargs -0 md5sum
) > "$TREE/md5sum.txt"

printf '\n=== 8. REBUILD V4-STYLE HYBRID BIOS/UEFI ISO ===\n'
if ! xorriso -as mkisofs \
    -r -V IULINUX_DEV \
    --grub2-mbr \
    "--interval:local_fs:0s-15s:zero_mbrpt,zero_gpt,zero_apm:$FROZEN" \
    --protective-msdos-label \
    -partition_cyl_align off -partition_offset 0 \
    -partition_hd_cyl 171 -partition_sec_hd 32 \
    -apm-block-size 2048 -hfsplus \
    -efi-boot-part --efi-boot-image \
    -c /boot.catalog \
    -b /boot/grub/i386-pc/eltorito.img \
    -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
    -eltorito-alt-boot -e /efi.img \
    -no-emul-boot -boot-load-size 16384 \
    -o "$WORK" "$TREE" > "$TMP/build.log" 2>&1; then
    tail -80 "$TMP/build.log"
    fail 'Hybrid ISO construction failed'
fi

printf '\n=== 9. VALIDATE BIOS, UEFI, GPT, AND EXACT ESP ===\n'
REPORT="$(xorriso -indev "$WORK" -report_el_torito plain 2>&1)"
grep -Eq 'El Torito boot img.*BIOS' <<< "$REPORT" || fail 'BIOS entry missing'
grep -Eq 'El Torito boot img.*UEFI' <<< "$REPORT" || fail 'UEFI entry missing'
sgdisk -v "$WORK"
PART2="$(sgdisk -i 2 "$WORK")"
grep -Fq 'C12A7328-F81F-11D2-BA4B-00A0C93EC93B' <<< "$PART2" || \
    fail 'Second GPT partition is not an ESP'
grep -Eq '^Partition size: 16384 sectors' <<< "$PART2" || \
    fail 'ESP is not 16384 sectors'
START="$(awk '/^First sector:/ {print $3}' <<< "$PART2")"
[[ "$START" =~ ^[0-9]+$ ]] || fail 'Invalid ESP starting sector'
dd if="$WORK" bs=512 skip="$START" count=16384 iflag=fullblock status=none | \
    cmp - "$TREE/efi.img" || fail 'Embedded ESP differs from trusted V4'

printf '\n=== 10. VERIFY ISO ROUND TRIP ===\n'
if ! xorriso -osirrox on -indev "$WORK" \
    -extract /efi.img "$TMP/efi-check.img" \
    -extract /casper/vmlinuz "$TMP/kernel-check" \
    -extract /casper/initrd "$TMP/initrd-check" \
    -extract /casper/filesystem.squashfs "$TMP/rootfs-check.squashfs" \
    > "$TMP/verify.log" 2>&1; then
    tail -60 "$TMP/verify.log"
    fail 'ISO extraction verification failed'
fi
cmp "$TREE/efi.img" "$TMP/efi-check.img"
cmp "$TREE/casper/vmlinuz" "$TMP/kernel-check"
cmp "$TREE/casper/initrd" "$TMP/initrd-check"
cmp "$TREE/casper/filesystem.squashfs" "$TMP/rootfs-check.squashfs"

printf '\n=== 11. PUBLISH ONLY NEW EXPERIMENTAL ARTIFACT ===\n'
[[ ! -e "$OUTPUT" && ! -L "$OUTPUT" ]] || fail 'Output appeared during build; refusing overwrite'
digest="$(sha256sum "$WORK")"
printf '%s  %s\n' "${digest%% *}" "$(basename "$OUTPUT")" > "$TMP/output.sha256"
ln -T -- "$WORK" "$OUTPUT" || fail 'Output was not published (existing path?)'
ln -T -- "$TMP/output.sha256" "$OUTPUT.sha256" || fail 'ISO published; checksum publication failed; do not overwrite'
(cd "$BUILD" && sha256sum -c "$(basename "$OUTPUT.sha256")")
printf '\n[PASS] STATIC VALIDATION COMPLETE\n'
printf 'EXPERIMENTAL LIVE ISO: %s\n' "$OUTPUT"
printf 'Remaining: Microsoft-enrolled Secure Boot VM boot; installer path NOT approved.\n'
