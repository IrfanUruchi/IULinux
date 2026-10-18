#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOTFS_DIR="${PROJECT_ROOT}/build/rootfs"

fail()
{
    echo "[FAIL] $*" >&2
    exit 1
}

package_status()
{
    dpkg-query \
        --admindir="${ROOTFS_DIR}/var/lib/dpkg" \
        -W \
        -f='${db:Status-Abbrev}' \
        "$1" 2>/dev/null || true
}

[[ -d "${ROOTFS_DIR}" ]] ||
    fail "Rootfs missing"

required_packages=(
    plasma-desktop
    plasma-workspace
    plasma-session-wayland
    kwin-wayland
    sddm
    dolphin
    ptyxis
    resources
    cifs-utils
    kde-spectacle
    libkpipewirerecord6
    pulseaudio-utils
    systemd-timesyncd
    plasma-nm
    plasma-pa
    pipewire
    wireplumber
    xwayland
    python3-dbus
    python3-gi
)

for package in "${required_packages[@]}"; do
    [[ "$(package_status "${package}")" == "ii " ]] ||
        fail "Desktop package missing: ${package}"
done

for package in \
    konsole \
    konsole-kpart \
    plasma-systemmonitor \
    gnome-system-monitor \
    gnome-terminal
do
    [[ "$(package_status "${package}")" != "ii " ]] ||
        fail "Superseded desktop package installed: ${package}"
done

[[ -x "${ROOTFS_DIR}/usr/bin/startplasma-wayland" ]] ||
    fail "startplasma-wayland missing"

[[ -x "${ROOTFS_DIR}/usr/bin/kwin_wayland" ]] ||
    fail "kwin_wayland missing"

[[ -x "${ROOTFS_DIR}/usr/bin/dolphin" ]] ||
    fail "Dolphin missing"

[[ -x "${ROOTFS_DIR}/usr/bin/ptyxis" ]] ||
    fail "Ptyxis missing"

ptyxis_desktop="${ROOTFS_DIR}/usr/share/applications/org.gnome.Ptyxis.desktop"

[[ -f "${ptyxis_desktop}" ]] ||
    fail "Ptyxis desktop entry missing"

xdg_terminals="${ROOTFS_DIR}/etc/xdg/xdg-terminals.list"

[[ -f "${xdg_terminals}" ]] ||
    fail "XDG terminal preference missing"

grep -qx 'org.gnome.Ptyxis.desktop:new-window' "${xdg_terminals}" ||
    fail "Ptyxis is not the XDG default terminal"

[[ -x "${ROOTFS_DIR}/usr/bin/resources" ]] ||
    fail "Resources missing"

[[ -x "${ROOTFS_DIR}/usr/bin/spectacle" ]] ||
    fail "Spectacle missing"

[[ -x "${ROOTFS_DIR}/usr/bin/pactl" ]] ||
    fail "pactl missing"

[[ -x "${ROOTFS_DIR}/usr/sbin/mount.cifs" ]] ||
    fail "mount.cifs missing"

session_default="${ROOTFS_DIR}/etc/xdg/ksmserverrc"

[[ -f "${session_default}" ]] ||
    fail "Plasma session default missing"

grep -qx 'loginMode=emptySession' "${session_default}" ||
    fail "Plasma does not default to an empty login session"

gpu_manager_dropin="${ROOTFS_DIR}/usr/lib/systemd/system/gpu-manager.service.d/10-iulinux-integrated.conf"

[[ -f "${gpu_manager_dropin}" ]] ||
    fail "Integrated gpu-manager drop-in missing"

grep -Fxq \
    'ConditionPathExists=!/etc/iulinux/nvidia-autoload-blocked' \
    "${gpu_manager_dropin}" ||
    fail "Integrated gpu-manager condition missing"

[[ -x "${ROOTFS_DIR}/usr/bin/iulinux-settings" ]] ||
    fail "IULinux Settings missing"

settings_backend="${ROOTFS_DIR}/usr/lib/iulinux/settings/main.py"
settings_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/Main.qml"
settings_overview_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/OverviewPage.qml"
settings_performance_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/PerformancePage.qml"
settings_display_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/DisplayPage.qml"
settings_network_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/NetworkBluetoothPage.qml"
settings_audio_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/AudioPage.qml"
settings_appearance_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/AppearanceDesktopPage.qml"
settings_input_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/InputPage.qml"
settings_storage_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/StoragePage.qml"
settings_apps_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/AppsUpdatesPage.qml"
settings_power_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/PowerBatteryPage.qml"
settings_about_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/AboutPage.qml"
settings_components="${ROOTFS_DIR}/usr/lib/iulinux/settings/components"
processor_power_helper="${ROOTFS_DIR}/usr/lib/iulinux/iulinux-processor-power-status"
processor_power_policy_helper="${ROOTFS_DIR}/usr/lib/iulinux/iulinux-processor-power-policy"
processor_power_policy_db="${ROOTFS_DIR}/usr/share/iulinux/processor-power/policies.json"

[[ -f "${settings_backend}" ]] ||
    fail "IULinux Settings backend missing"

[[ -f "${settings_qml}" ]] ||
    fail "IULinux Settings QML missing"

[[ -f "${settings_power_qml}" ]] ||
    fail "IULinux Power & Battery page missing"

[[ -f "${settings_about_qml}" ]] ||
    fail "IULinux About page missing"

grep -Fq 'def refreshStorage(self):' "${settings_backend}" ||
    fail "Overview storage backend missing"

grep -Fq 'def storageUsedGiB(self):' "${settings_backend}" ||
    fail "storage usage property missing"

grep -Fq 'def storageDriveCount(self):' "${settings_backend}" ||
    fail "physical drive count property missing"

grep -Fq 'def architectureFriendly(self):' "${settings_backend}" ||
    fail "human-readable architecture property missing"

grep -Fq 'def baseSystem(self):' "${settings_backend}" ||
    fail "base-system identity property missing"

grep -Fq 'page.backend.storageUsedGiB' "${settings_overview_qml}" ||
    fail "Overview storage usage is not connected"

grep -Fq 'page.backend.storageDriveCount' "${settings_overview_qml}" ||
    fail "Overview drive count is not connected"

if grep -Fq 'page.backend.kernel' "${settings_overview_qml}"; then
    fail "raw kernel should not appear on Overview"
fi

grep -Fq 'page.backend.kernel' "${settings_about_qml}" ||
    fail "kernel missing from About technical details"

grep -Fq 'page.backend.architectureFriendly' "${settings_about_qml}" ||
    fail "human-readable architecture missing from About"

grep -Fq 'Pages.AboutPage' "${settings_qml}" ||
    fail "About page is not wired into Settings"

[[ -f "${settings_overview_qml}" ]] ||
    fail "IULinux Overview page missing"

[[ -f "${settings_performance_qml}" ]] ||
    fail "IULinux Performance page missing"

for component in \
    SettingsPage.qml \
    SettingsSection.qml \
    StatusMetric.qml \
    SettingsRow.qml \
    ModeSelector.qml \
    DisclosureSection.qml
do
    [[ -f "${settings_components}/${component}" ]] ||
        fail "IULinux Settings component missing: ${component}"
done

grep -Fq 'graphicsRestartPrompt = Signal(str)' "${settings_backend}" ||
    fail "graphics restart prompt signal missing"

grep -Fq 'self.graphicsRestartPrompt.emit(mode)' "${settings_backend}" ||
    fail "graphics restart prompt is not emitted after a successful request"

grep -Fq 'def rebootSystem(self):' "${settings_backend}" ||
    fail "normal reboot backend missing"

grep -Fq '"/usr/bin/systemctl"' "${settings_backend}" ||
    fail "graphics restart does not use systemd"

grep -Fq '"reboot"' "${settings_backend}" ||
    fail "graphics restart systemd action missing"

grep -Fq 'onGraphicsRestartPrompt(mode)' "${settings_qml}" ||
    fail "graphics restart prompt is not connected in QML"

grep -Fq 'text: "Restart Later"' "${settings_qml}" ||
    fail "Restart Later action missing"

grep -Fq 'text: "Restart Now"' "${settings_qml}" ||
    fail "Restart Now action missing"

grep -Fq 'systemBackend.rebootSystem()' "${settings_qml}" ||
    fail "Restart Now is not connected to the reboot backend"

performance_status="${ROOTFS_DIR}/usr/lib/iulinux/iulinux-performance-status"

[[ -x "${performance_status}" ]] ||
    fail "IULinux performance telemetry missing"

grep -Fq 'IULINUX_POWER_SUPPLY_ROOT' "${performance_status}" ||
    fail "battery telemetry does not support an isolated sysfs test root"

grep -Fq '"battery": power_supply["battery"]' "${performance_status}" ||
    fail "battery telemetry missing from performance status"

grep -Fq 'def batteryPresent(self):' "${settings_backend}" ||
    fail "battery presence backend property missing"

grep -Fq 'def batteryHealthPercent(self):' "${settings_backend}" ||
    fail "battery health backend property missing"

grep -Fq 'def externalPowerOnline(self):' "${settings_backend}" ||
    fail "external-power backend property missing"

grep -Fq 'titleText:' "${settings_power_qml}" &&
grep -Fq '"Power & Battery"' "${settings_power_qml}" ||
    fail "Power & Battery page missing"

grep -Fq 'page.backend.batteryHealthPercent' "${settings_power_qml}" ||
    fail "Power & Battery health telemetry is not connected"

grep -Fq 'page.backend.batteryPowerW' "${settings_power_qml}" ||
    fail "Power & Battery draw telemetry is not connected"

grep -Fq 'page.backend.externalPowerOnline' "${settings_power_qml}" ||
    fail "Power & Battery external-power telemetry is not connected"


[[ -x "${processor_power_helper}" ]] ||
    fail "processor power detector missing or not executable"

grep -Fq 'processorPowerChanged = Signal()' "${settings_backend}" ||
    fail "processor power Settings signal missing"

grep -Fq 'def processorPowerJson(self):' "${settings_backend}" ||
    fail "processor power read-only Settings backend missing"

grep -Fq 'def processorPowerAvailable(self):' "${settings_backend}" ||
    fail "processor power availability property missing"

grep -Fq 'def refreshProcessorPower(self):' "${settings_backend}" ||
    fail "processor power refresh backend missing"

grep -Fq '/usr/lib/iulinux/iulinux-processor-power-status' "${settings_backend}" ||
    fail "Settings is not using the processor power detector"

grep -Fq '"Processor Power Limits"' "${settings_power_qml}" ||
    fail "Power & Battery processor power section missing"

grep -Fq '"Recommended"' "${settings_power_qml}" ||
    fail "processor power Recommended mode missing"

grep -Fq '"Custom"' "${settings_power_qml}" ||
    fail "processor power Custom mode missing"

grep -Fq 'Controls.Slider' "${settings_power_qml}" ||
    fail "processor power sliders missing"

grep -Fq '"Higher power limits can increase processor temperatures, fan noise and power consumption."' "${settings_power_qml}" ||
    fail "processor power thermal warning missing"

grep -Fq 'function processorPowerRangeFraction(' "${settings_power_qml}" ||
    fail "processor power generic range normalization missing"

grep -Fq 'function processorPowerCustomIntensity()' "${settings_power_qml}" ||
    fail "processor power generic range intensity missing"

grep -Fq 'function processorPowerGuidanceText()' "${settings_power_qml}" ||
    fail "processor power dynamic guidance missing"

grep -Fq 'intensity >= 0.80' "${settings_power_qml}" ||
    fail "processor high-power 80 percent threshold missing"

grep -Fq 'intensity >= 0.90' "${settings_power_qml}" ||
    fail "processor very-high-power 90 percent threshold missing"

grep -Fq '"High power range.' "${settings_power_qml}" ||
    fail "processor high-power guidance missing"

grep -Fq '"Very high power range.' "${settings_power_qml}" ||
    fail "processor very-high-power guidance missing"


grep -Fq 'function processorPowerCustomLowIntensity()' "${settings_power_qml}" ||
    fail "processor low-range normalization missing"

grep -Fq 'function processorPowerGuidanceElevated()' "${settings_power_qml}" ||
    fail "processor symmetric guidance styling missing"

grep -Fq 'lowIntensity <= 0.10' "${settings_power_qml}" ||
    fail "processor very-low 10 percent threshold missing"

grep -Fq 'lowIntensity <= 0.20' "${settings_power_qml}" ||
    fail "processor low 20 percent threshold missing"

grep -Fq '"Very low power range.' "${settings_power_qml}" ||
    fail "processor very-low-power guidance missing"

grep -Fq '"Low power range.' "${settings_power_qml}" ||
    fail "processor low-power guidance missing"

grep -Fq '"Extreme power range.' "${settings_power_qml}" ||
    fail "processor split-extreme guidance missing"

grep -Fq 'def setProcessorPowerLimits(' "${settings_backend}" ||
    fail "processor custom-power backend missing"

grep -Fq 'def restoreRecommendedProcessorPower(self):' "${settings_backend}" ||
    fail "processor Recommended restore backend missing"

grep -Fq '"/usr/bin/pkexec"' "${settings_backend}" ||
    fail "processor power authorization path missing"

grep -Fq 'page.processorDomain().constraints' "${settings_power_qml}" ||
    fail "processor constraints are not rendered dynamically"

grep -Fq '"Backend-defined"' "${settings_power_qml}" ||
    fail "backend-defined processor semantics support missing"

grep -Fq 'signal openPowerBatteryRequested()' "${settings_performance_qml}" ||
    fail "Performance processor-power shortcut signal missing"

grep -Fq '"Open Power & Battery"' "${settings_performance_qml}" ||
    fail "Performance processor-power shortcut button missing"


[[ -x "${processor_power_policy_helper}" ]] ||
    fail "processor power validation policy helper missing"

[[ -r "${processor_power_policy_db}" ]] ||
    fail "processor power validation policy database missing"

grep -Fq 'def processorPowerPolicyJson(self):' "${settings_backend}" ||
    fail "processor power validation policy backend missing"

grep -Fq 'def refreshProcessorPowerPolicy(self):' "${settings_backend}" ||
    fail "processor power validation refresh missing"

grep -Fq 'def processorPowerValidation(self):' "${settings_backend}" ||
    fail "processor validation display property missing"

grep -Fq 'def processorPowerFirmware(self):' "${settings_backend}" ||
    fail "processor firmware display property missing"

grep -Fq 'def processorPowerControls(self):' "${settings_backend}" ||
    fail "processor controls display property missing"

grep -Fq '"Validation"' "${settings_power_qml}" ||
    fail "processor validation metric missing"

grep -Fq '"Firmware"' "${settings_power_qml}" ||
    fail "processor firmware metric missing"

grep -Fq '"Controls"' "${settings_power_qml}" ||
    fail "processor controls metric missing"

grep -Fq '"Hardware policy"' "${settings_power_qml}" ||
    fail "processor hardware-policy row missing"

grep -Fq 'page.backend.processorPowerValidation' "${settings_performance_qml}" ||
    fail "Performance page does not expose processor validation state"

if grep -Fq '"Detection only"' "${settings_power_qml}"; then
    fail "obsolete processor Detection-only policy label remains"
fi

grep -Fq 'onOpenPowerBatteryRequested:' "${settings_qml}" ||
    fail "processor-power shortcut routing missing"

grep -Fq 'root.currentPage = 3' "${settings_qml}" ||
    fail "processor-power shortcut does not open Power & Battery"


settings_profiles_qml="${ROOTFS_DIR}/usr/lib/iulinux/settings/pages/ProfilesPage.qml"
settings_profile_card="${ROOTFS_DIR}/usr/lib/iulinux/settings/components/ProfileCard.qml"
settings_category_card="${ROOTFS_DIR}/usr/lib/iulinux/settings/components/CategoryCard.qml"

[[ -f "${settings_profiles_qml}" ]] ||
    fail "IULinux Profiles Settings page missing"

[[ -f "${settings_profile_card}" ]] ||
    fail "IULinux ProfileCard component missing"

[[ -f "${settings_category_card}" ]] ||
    fail "IULinux CategoryCard component missing"

grep -Fq '"category": values.get(' "${settings_backend}" ||
    fail "profile category metadata missing from Settings backend"

grep -Fq '"hidden": (' "${settings_backend}" ||
    fail "hidden legacy profile support missing"

grep -Fq '"definitionChanged":' "${settings_backend}" ||
    fail "installed profile definition drift support missing"

grep -Fq '"Architecture & CAD"' "${settings_profiles_qml}" ||
    fail "Architecture & CAD category missing"

grep -Fq '"Graphic Design"' "${settings_profiles_qml}" ||
    fail "Graphic Design category missing"

grep -Fq '"Media & Creation"' "${settings_profiles_qml}" ||
    fail "Media & Creation category missing"

grep -Fq '"Software & Compute"' "${settings_profiles_qml}" ||
    fail "Software & Compute category missing"

grep -Fq '"Engineering"' "${settings_profiles_qml}" ||
    fail "Engineering category missing"

grep -Fq '"Gaming"' "${settings_profiles_qml}" ||
    fail "Gaming category missing"

grep -Fq 'QProcess' "${settings_backend}" ||
    fail "profile operations are not asynchronous"

grep -Fq 'def refreshProfiles(self):' "${settings_backend}" ||
    fail "profile discovery backend missing"

grep -Fq 'def installProfile(self, profile_id):' "${settings_backend}" ||
    fail "profile install backend missing"

grep -Fq 'def removeProfile(self, profile_id):' "${settings_backend}" ||
    fail "profile remove backend missing"

grep -Fq '"/usr/bin/pkexec"' "${settings_backend}" ||
    fail "profile authorization path missing"

grep -Fq '"/usr/bin/iulinux-profile"' "${settings_backend}" ||
    fail "Settings does not use the hardened profile engine"

grep -Fq 'Pages.ProfilesPage' "${settings_qml}" ||
    fail "Developer & Profiles page not wired into Settings"

grep -Fq '"Lower energy use"' "${settings_performance_qml}" ||
    fail "device-neutral power wording missing"

[[ -f "${ROOTFS_DIR}/usr/share/applications/com.iulinux.Settings.desktop" ]] ||
    fail "IULinux Settings desktop entry missing"

[[ -f "${ROOTFS_DIR}/usr/share/plasma/plasmoids/com.iulinux.performance/metadata.json" ]] ||
    fail "IULinux performance plasmoid metadata missing"

[[ -f "${ROOTFS_DIR}/usr/share/plasma/plasmoids/com.iulinux.performance/contents/ui/main.qml" ]] ||
    fail "IULinux performance plasmoid UI missing"

colorizer_root="${ROOTFS_DIR}/usr/share/plasma/plasmoids/luisbocanegra.panel.colorizer"
colorizer_doc="${ROOTFS_DIR}/usr/share/doc/iulinux/third-party/panel-colorizer"
dock_preset="${colorizer_root}/contents/ui/presets/IULinux Dock/settings.json"
layout="${ROOTFS_DIR}/usr/share/plasma/look-and-feel/com.iulinux.desktop/contents/layouts/org.kde.plasma.desktop-layout.js"

[[ -f "${colorizer_root}/metadata.json" ]] ||
    fail "Panel Colorizer metadata missing"

grep -Eq '"Id"[[:space:]]*:[[:space:]]*"luisbocanegra\.panel\.colorizer"'     "${colorizer_root}/metadata.json" ||
    fail "Panel Colorizer plugin ID mismatch"

grep -Eq '"Version"[[:space:]]*:[[:space:]]*"8\.0\.0"'     "${colorizer_root}/metadata.json" ||
    fail "Panel Colorizer version mismatch"

grep -Eq '"License"[[:space:]]*:[[:space:]]*"GPL-3\.0"'     "${colorizer_root}/metadata.json" ||
    fail "Panel Colorizer license metadata mismatch"

[[ -f "${colorizer_doc}/LICENSE" ]] ||
    fail "Panel Colorizer license file missing"

[[ -f "${colorizer_doc}/NOTICE" ]] ||
    fail "Panel Colorizer notice missing"

[[ -f "${dock_preset}" ]] ||
    fail "IULinux Dock preset missing"

dock_sha256="$(
    sha256sum "${dock_preset}" |
        awk '{print $1}'
)"

[[ "${dock_sha256}" == "617cb212687b4d6106d384106c24b0366e4579066bebe18ccf4afdd2dfd1bdc0" ]] ||
    fail "IULinux Dock preset checksum mismatch"

[[ -f "${layout}" ]] ||
    fail "IULinux Plasma layout missing"

[[ "$(grep -c '^[[:space:]]*addGap();[[:space:]]*$' "${layout}")" -eq 2 ]] ||
    fail "IULinux dock does not contain exactly two spacer boundaries"

grep -A1 '"length",' "${layout}" |
    grep -Eq '^[[:space:]]*40[[:space:]]*$' ||
    fail "IULinux dock spacer length is not 40 px"

grep -Fq 'tasks.currentConfigGroup = ["General"];' "${layout}" ||
    fail "Icons-only Task Manager configuration group is not General"

! grep -Fq '"separateLaunchers"' "${layout}" ||
    fail "Icons-only Task Manager contains unsupported separateLaunchers override"

grep -Fq '"luisbocanegra.panel.colorizer"' "${layout}" ||
    fail "Panel Colorizer is not present in IULinux panel layout"

grep -A1 '"hideWidget",' "${layout}" |
    grep -Eq '^[[:space:]]*true[[:space:]]*$' ||
    fail "Panel Colorizer controller is not hidden"

grep -A1 '"islandsEnabled",' "${layout}" |
    grep -Eq '^[[:space:]]*true[[:space:]]*$' ||
    fail "Panel Colorizer widget islands are not enabled"

grep -A1 '"islandSeparatorWidget",' "${layout}" |
    grep -Fq '"org.kde.plasma.panelspacer"' ||
    fail "Panel Colorizer does not use native Plasma spacers"

grep -A1 '"islandSeparatorPairing",' "${layout}" |
    grep -Eq '^[[:space:]]*false[[:space:]]*$' ||
    fail "Panel Colorizer separator pairing is enabled"

grep -A1 '"blacklistIslandSeparator",' "${layout}" |
    grep -Eq '^[[:space:]]*true[[:space:]]*$' ||
    fail "Panel Colorizer spacer blacklist is disabled"

grep -Fq '/usr/share/plasma/plasmoids/luisbocanegra.panel.colorizer/contents/ui/presets/IULinux Dock'     "${layout}" ||
    fail "IULinux Dock preset is not configured for automatic loading"

terminal="$(
    readlink \
        "${ROOTFS_DIR}/etc/alternatives/x-terminal-emulator" \
        2>/dev/null || true
)"

[[ "${terminal}" == "/usr/bin/xdg-terminal-exec" ]] ||
    fail "xdg-terminal-exec is not the legacy terminal compatibility bridge"

[[ -e "${ROOTFS_DIR}/etc/systemd/system/default.target" ]] ||
    fail "default systemd target missing"

default_target="$(
    readlink "${ROOTFS_DIR}/etc/systemd/system/default.target" || true
)"

[[ "${default_target}" == "/usr/lib/systemd/system/graphical.target" ]] ||
    fail "Default target is not graphical.target"

grep -qx 'ID=iulinux' \
    "${ROOTFS_DIR}/usr/lib/os-release" ||
    fail "IULinux identity missing"

grep -Fq 'def _processorPowerDetectedRangeValue(' "${settings_backend}" ||
    fail "processor detected-role range backend missing"

grep -Fq '"control_ranges"' "${settings_backend}" ||
    fail "processor Settings backend is not consuming detected control ranges"

grep -Fq '"max_w"' "${settings_backend}" ||
    fail "processor Settings backend is not consuming PL role maxima"


[[ -f "${settings_display_qml}" ]] ||
    fail "IULinux Display page missing"

[[ -x "${ROOTFS_DIR}/usr/lib/iulinux/iulinux-display-status" ]] ||
    fail "IULinux display detector missing"

grep -Fq 'displayChanged = Signal()' "${settings_backend}" ||
    fail "display backend signal missing"

grep -Fq 'def refreshDisplay(self):' "${settings_backend}" ||
    fail "display detector backend missing"

grep -Fq 'def openDisplayConfiguration(self):' "${settings_backend}" ||
    fail "display configuration launcher missing"

grep -Fq 'Pages.DisplayPage' "${settings_qml}" ||
    fail "Display page not wired into Settings stack"

grep -Fq '"Connected Displays"' "${settings_display_qml}" ||
    fail "Display overview section missing"

grep -Fq '"Configure Displays"' "${settings_display_qml}" ||
    fail "Display configuration action missing"

grep -Fq 'Components.DisclosureSection' "${settings_display_qml}" ||
    fail "Display technical-details disclosure missing"


[[ -f "${settings_network_qml}" ]] ||
    fail "IULinux Network & Bluetooth page missing"

[[ -x "${ROOTFS_DIR}/usr/lib/iulinux/iulinux-connectivity-status" ]] ||
    fail "IULinux connectivity detector missing"

grep -Fq 'connectivityChanged = Signal()' "${settings_backend}" ||
    fail "connectivity backend signal missing"

grep -Fq 'def refreshConnectivity(self):' "${settings_backend}" ||
    fail "connectivity detector backend missing"

grep -Fq 'def openNetworkConfiguration(self):' "${settings_backend}" ||
    fail "network configuration launcher missing"

grep -Fq 'def openBluetoothConfiguration(self):' "${settings_backend}" ||
    fail "Bluetooth configuration launcher missing"

grep -Fq 'Pages.NetworkBluetoothPage' "${settings_qml}" ||
    fail "Network & Bluetooth page not wired into Settings"

grep -Fq '"Network Settings"' "${settings_network_qml}" ||
    fail "Network Settings action missing"

grep -Fq '"Bluetooth Settings"' "${settings_network_qml}" ||
    fail "Bluetooth Settings action missing"

grep -Fq 'Components.DisclosureSection' "${settings_network_qml}" ||
    fail "Network technical details disclosure missing"


[[ -f "${settings_audio_qml}" ]] ||
    fail "IULinux Audio page missing"

[[ -x "${ROOTFS_DIR}/usr/lib/iulinux/iulinux-audio-status" ]] ||
    fail "IULinux audio detector missing"

grep -Fq 'audioChanged = Signal()' "${settings_backend}" ||
    fail "audio backend signal missing"

grep -Fq 'def refreshAudio(self):' "${settings_backend}" ||
    fail "audio detector backend missing"

grep -Fq 'def openAudioConfiguration(self):' "${settings_backend}" ||
    fail "audio configuration launcher missing"

grep -Fq 'Pages.AudioPage' "${settings_qml}" ||
    fail "Audio page not wired into Settings"

grep -Fq '"Output"' "${settings_audio_qml}" ||
    fail "Audio output section missing"

grep -Fq '"Input"' "${settings_audio_qml}" ||
    fail "Audio input section missing"

grep -Fq '"Audio Settings"' "${settings_audio_qml}" ||
    fail "Audio Settings action missing"

grep -Fq 'Components.DisclosureSection' "${settings_audio_qml}" ||
    fail "Audio technical details disclosure missing"


[[ -f "${settings_appearance_qml}" ]] ||
    fail "IULinux Appearance & Desktop page missing"

[[ -x "${ROOTFS_DIR}/usr/lib/iulinux/iulinux-appearance-status" ]] ||
    fail "IULinux appearance detector missing"

grep -Fq 'appearanceChanged = Signal()' "${settings_backend}" ||
    fail "appearance backend signal missing"

grep -Fq 'def refreshAppearance(self):' "${settings_backend}" ||
    fail "appearance detector backend missing"

grep -Fq 'def openGlobalThemeConfiguration(self):' "${settings_backend}" ||
    fail "global-theme launcher missing"

grep -Fq 'def openWallpaperConfiguration(self):' "${settings_backend}" ||
    fail "wallpaper launcher missing"

grep -Fq 'def openDesktopEffectsConfiguration(self):' "${settings_backend}" ||
    fail "desktop-effects launcher missing"

grep -Fq 'Pages.AppearanceDesktopPage' "${settings_qml}" ||
    fail "Appearance & Desktop page not wired into Settings"

grep -Fq '"Global Theme"' "${settings_appearance_qml}" ||
    fail "Global Theme action missing"

grep -Fq '"Wallpaper"' "${settings_appearance_qml}" ||
    fail "Wallpaper action missing"

grep -Fq '"Desktop Effects"' "${settings_appearance_qml}" ||
    fail "Desktop Effects action missing"

grep -Fq 'Components.DisclosureSection' "${settings_appearance_qml}" ||
    fail "Appearance technical details disclosure missing"


[[ -f "${settings_input_qml}" ]] ||
    fail "IULinux Input page missing"

[[ -x "${ROOTFS_DIR}/usr/lib/iulinux/iulinux-input-status" ]] ||
    fail "IULinux input detector missing"

grep -Fq 'inputChanged = Signal()' "${settings_backend}" ||
    fail "input backend signal missing"

grep -Fq 'def refreshInput(self):' "${settings_backend}" ||
    fail "input detector backend missing"

grep -Fq 'def openKeyboardConfiguration(self):' "${settings_backend}" ||
    fail "keyboard configuration launcher missing"

grep -Fq 'def openTouchpadConfiguration(self):' "${settings_backend}" ||
    fail "touchpad configuration launcher missing"

grep -Fq 'def openShortcutsConfiguration(self):' "${settings_backend}" ||
    fail "shortcut configuration launcher missing"

grep -Fq 'Pages.InputPage' "${settings_qml}" ||
    fail "Input page not wired into Settings"

grep -Fq '"Keyboard Settings"' "${settings_input_qml}" ||
    fail "Keyboard Settings action missing"

grep -Fq '"Shortcuts"' "${settings_input_qml}" ||
    fail "Shortcuts action missing"

grep -Fq '"Pointer & Touch"' "${settings_input_qml}" ||
    fail "Pointer & Touch section missing"

grep -Fq 'Components.DisclosureSection' "${settings_input_qml}" ||
    fail "Input technical details disclosure missing"


[[ -f "${settings_storage_qml}" ]] ||
    fail "IULinux Storage page missing"

[[ -x "${ROOTFS_DIR}/usr/lib/iulinux/iulinux-storage-status" ]] ||
    fail "IULinux storage detail detector missing"

grep -Fq 'storageDetailsChanged = Signal()' "${settings_backend}" ||
    fail "storage detail backend signal missing"

grep -Fq 'def refreshStorageDetails(self):' "${settings_backend}" ||
    fail "storage detail backend missing"

grep -Fq 'def storageDetailsJson(self):' "${settings_backend}" ||
    fail "storage detail property missing"

grep -Fq 'def openBlockDevicesConfiguration(self):' "${settings_backend}" ||
    fail "block-devices launcher missing"

grep -Fq 'def openRemovableDevicesConfiguration(self):' "${settings_backend}" ||
    fail "removable-devices launcher missing"

grep -Fq 'Pages.StoragePage' "${settings_qml}" ||
    fail "Storage page not wired into Settings"

grep -Fq '"System Storage"' "${settings_storage_qml}" ||
    fail "System Storage section missing"

grep -Fq 'page.backend.storageUsedGiB' "${settings_storage_qml}" ||
    fail "Storage page does not reuse existing usage backend"

grep -Fq '"Storage Devices"' "${settings_storage_qml}" ||
    fail "Storage Devices action missing"

grep -Fq '"Removable Devices"' "${settings_storage_qml}" ||
    fail "Removable Devices action missing"

grep -Fq 'Components.DisclosureSection' "${settings_storage_qml}" ||
    fail "Storage technical-details disclosure missing"


[[ -f "${settings_apps_qml}" ]] ||
    fail "IULinux Apps & Updates page missing"

[[ -x "${ROOTFS_DIR}/usr/lib/iulinux/iulinux-apps-status" ]] ||
    fail "IULinux apps status helper missing"

grep -Fq 'appsChanged = Signal()' "${settings_backend}" ||
    fail "Apps backend signal missing"

grep -Fq 'def refreshApps(self):' "${settings_backend}" ||
    fail "Apps backend refresh missing"

grep -Fq 'def searchSoftware(self, query):' "${settings_backend}" ||
    fail "Software search launcher missing"

grep -Fq 'def openSoftwareApplication(self, component_id):' "${settings_backend}" ||
    fail "AppStream application launcher missing"

grep -Fq 'Pages.AppsUpdatesPage' "${settings_qml}" ||
    fail "Apps & Updates page not wired into Settings"

grep -Fq '"Get Apps"' "${settings_apps_qml}" ||
    fail "Get Apps section missing"

grep -Fq '"Featured"' "${settings_apps_qml}" ||
    fail "Featured apps section missing"

grep -Fq '"System Updates"' "${settings_apps_qml}" ||
    fail "System Updates section missing"

grep -Fq '"Firmware"' "${settings_apps_qml}" ||
    fail "Firmware section missing"

grep -Fq '"AppStream"' "${settings_apps_qml}" ||
    fail "AppStream technical detail missing"

grep -Fq '"PackageKit"' "${settings_apps_qml}" ||
    fail "PackageKit technical detail missing"

grep -Fq '"Polkit"' "${settings_apps_qml}" ||
    fail "Polkit technical detail missing"

grep -Fq 'Components.DisclosureSection' "${settings_apps_qml}" ||
    fail "Apps technical disclosure missing"


[[ -x "${ROOTFS_DIR}/usr/lib/iulinux/iulinux-firmware-status" ]] ||
    fail "IULinux firmware status helper missing"

grep -Fq 'firmwareChanged = Signal()' "${settings_backend}" ||
    fail "firmware backend signal missing"

grep -Fq 'def refreshFirmware(self):' "${settings_backend}" ||
    fail "firmware backend refresh missing"

grep -Fq 'def reviewFirmwareUpdate(' "${settings_backend}" ||
    fail "firmware review handoff missing"

grep -Fq '"Review Update"' "${settings_apps_qml}" ||
    fail "firmware Review Update action missing"

grep -Fq '"Trusted metadata"' "${settings_apps_qml}" ||
    fail "trusted firmware metadata state missing"

grep -Fq '"Payload flag"' "${settings_apps_qml}" ||
    fail "firmware payload flag distinction missing"

grep -Fq '"Discover → fwupd"' "${settings_apps_qml}" ||
    fail "firmware upstream install path missing"

echo "[PASS] IULinux KDE Plasma desktop"
