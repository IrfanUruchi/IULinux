#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOTFS_DIR="${PROJECT_ROOT}/build/rootfs"

fail()
{
    echo "[FAIL] $*" >&2
    exit 1
}

SETTINGS="${ROOTFS_DIR}/etc/calamares/settings.conf"
BRANDING="${ROOTFS_DIR}/etc/calamares/branding/iulinux/branding.desc"
BOOTLOADER="${ROOTFS_DIR}/etc/calamares/modules/bootloader.conf"
PARTITION="${ROOTFS_DIR}/etc/calamares/modules/partition.conf"
CLEANUP="${ROOTFS_DIR}/etc/calamares/modules/shellprocess_target_cleanup.conf"
DESKTOP="${ROOTFS_DIR}/usr/share/applications/iulinux-installer.desktop"
LAUNCHER="${ROOTFS_DIR}/usr/bin/iulinux-installer"
PROMPT="${ROOTFS_DIR}/usr/bin/iulinux-installer-prompt"
AUTOSTART="${ROOTFS_DIR}/etc/xdg/autostart/iulinux-installer-prompt.desktop"

for file in \
    "${SETTINGS}" \
    "${BRANDING}" \
    "${BOOTLOADER}" \
    "${PARTITION}" \
    "${CLEANUP}" \
    "${DESKTOP}" \
    "${LAUNCHER}" \
    "${PROMPT}" \
    "${AUTOSTART}"
do
    [[ -s "${file}" ]] ||
        fail "Installer configuration missing: ${file}"
done

for package in \
    calamares \
    squashfs-tools \
    rsync \
    rsync \
    grub-pc-bin \
    grub-efi-amd64-bin \
    efibootmgr
do
    status="$(
        dpkg-query \
            --admindir="${ROOTFS_DIR}/var/lib/dpkg" \
            -W \
            -f='${db:Status-Abbrev}' \
            "${package}" 2>/dev/null || true
    )"

    [[ "${status}" == "ii " ]] ||
        fail "Installer runtime package missing: ${package}"
done

grep -qx 'branding: iulinux' "${SETTINGS}" ||
    fail "IULinux Calamares branding not selected"

grep -q 'shellprocess@target_cleanup' "${SETTINGS}" ||
    fail "Target cleanup job missing"

if grep -qE '(^|[[:space:]-])removeuser([[:space:]]|$)' "${SETTINGS}"; then
    fail "removeuser must not be used for Casper-created runtime user"
fi

grep -qx 'efiBootloaderId: "iulinux"' "${BOOTLOADER}" ||
    fail "Installed EFI bootloader ID is not IULinux"

grep -qx 'defaultFileSystemType: "ext4"' "${PARTITION}" ||
    fail "Installer-0B must default to ext4"

grep -qx 'enableLuksAutomatedPartitioning: false' "${PARTITION}" ||
    fail "Installer-0B encryption must remain disabled"

grep -qF \
    'rm -f /etc/sddm.conf.d/iulinux-live.conf' \
    "${CLEANUP}" ||
    fail "Live SDDM cleanup missing"

if grep -q 'autoremove' "${CLEANUP}"; then
    fail "Installer cleanup must not autoremove packages"
fi

grep -qx 'Name=Install IULinux' "${DESKTOP}" ||
    fail "Install IULinux desktop entry missing"

grep -qx 'Icon=iulinux' "${DESKTOP}" ||
    fail "Installer does not use IULinux icon"

grep -qx 'Exec=sudo -E /usr/bin/iulinux-installer' "${DESKTOP}" ||
    fail "Installer desktop entry does not invoke IULinux launcher"

[[ -x "${LAUNCHER}" ]] ||
    fail "IULinux installer launcher is not executable"

grep -qF 'exec /usr/bin/calamares -D8' "${LAUNCHER}" ||
    fail "IULinux installer launcher does not start Calamares"

[[ -x "${PROMPT}" ]] ||
    fail "IULinux live installer prompt is not executable"

grep -qx 'Exec=/usr/bin/iulinux-installer-prompt' "${AUTOSTART}" ||
    fail "IULinux installer prompt is not configured for live autostart"

grep -qF 'rm -f /usr/bin/iulinux-installer-prompt' "${CLEANUP}" ||
    fail "Installed-system prompt cleanup missing"

grep -qF 'rm -f /etc/xdg/autostart/iulinux-installer-prompt.desktop' "${CLEANUP}" ||
    fail "Installed-system autostart cleanup missing"

grep -q 'shellprocess@kernel_copy' "${SETTINGS}" ||
    fail "Installed kernel copy stage missing"

[[ -s "${ROOTFS_DIR}/etc/calamares/modules/shellprocess_kernel_copy.conf" ]] ||
    fail "Kernel copy configuration missing"

[[ -x "${ROOTFS_DIR}/usr/libexec/iulinux-install-kernel" ]] ||
    fail "IULinux installed-kernel helper missing"

grep -qF '/usr/libexec/iulinux-install-kernel'     "${ROOTFS_DIR}/etc/calamares/modules/shellprocess_kernel_copy.conf" ||
    fail "Kernel-copy job does not use IULinux helper"



LOCALE_POLICY="${ROOTFS_DIR}/usr/libexec/iulinux-locale-policy"
LOCALE_POLICY_MODULE="${ROOTFS_DIR}/etc/calamares/modules/shellprocess_locale_policy.conf"

[[ -x "${LOCALE_POLICY}" ]] ||
    fail "IULinux locale policy helper missing"

bash -n "${LOCALE_POLICY}" ||
    fail "IULinux locale policy helper syntax"

[[ -s "${LOCALE_POLICY_MODULE}" ]] ||
    fail "IULinux locale policy Calamares module missing"

grep -qF 'dontChroot: false' "${LOCALE_POLICY_MODULE}" ||
    fail "locale policy must execute inside installed target"

grep -qF '/usr/libexec/iulinux-locale-policy' "${LOCALE_POLICY_MODULE}" ||
    fail "locale policy module does not invoke IULinux helper"

grep -qF 'id: locale_policy' "${SETTINGS}" ||
    fail "locale policy shellprocess instance missing"

grep -qF 'shellprocess@locale_policy' "${SETTINGS}" ||
    fail "locale policy missing from Calamares execution sequence"

exec_block="$(
    sed -n \
        '/^[[:space:]]*- exec:/,/^[[:space:]]*- show:/p' \
        "${SETTINGS}"
)"

localecfg_line="$(
    grep -nE '^[[:space:]]*- localecfg[[:space:]]*$' \
        <<<"${exec_block}" |
        cut -d: -f1
)"

locale_policy_line="$(
    grep -nE \
        '^[[:space:]]*- shellprocess@locale_policy[[:space:]]*$' \
        <<<"${exec_block}" |
        cut -d: -f1
)"

users_line="$(
    grep -nE '^[[:space:]]*- users[[:space:]]*$' \
        <<<"${exec_block}" |
        cut -d: -f1
)"

[[ -n "${localecfg_line}" &&
   -n "${locale_policy_line}" &&
   -n "${users_line}" &&
   "${localecfg_line}" -lt "${locale_policy_line}" &&
   "${locale_policy_line}" -lt "${users_line}" ]] ||
    fail "locale policy execution ordering invalid"

grep -qF '"LC_TIME=${lang}"' "${LOCALE_POLICY}" ||
    fail "locale policy does not derive LC_TIME from LANG"

! grep -Eq \
    'LC_TIME=(en_US|mk_MK|de_DE|sq_[A-Z]{2})' \
    "${LOCALE_POLICY}" ||
    fail "locale policy hardcodes a regional language"

grep -qF \
    'rm -f /usr/libexec/iulinux-locale-policy' \
    "${CLEANUP}" ||
    fail "installer-only locale helper is not cleaned from target"

echo "[PASS] IULinux interface-language date/time locale policy"

echo "[PASS] IULinux Calamares configuration"
