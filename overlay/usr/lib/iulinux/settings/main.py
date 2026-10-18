#!/usr/bin/python3

import json
import os
import shlex
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    Property,
    QProcess,
    QTimer,
    Signal,
    Slot,
    QUrl,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine


class SystemBackend(QObject):
    telemetryChanged = Signal()
    actionErrorChanged = Signal()
    powerProfilesChanged = Signal()
    graphicsChanged = Signal()
    graphicsRestartPrompt = Signal(str)
    profilesChanged = Signal()
    profileOperationChanged = Signal()
    storageChanged = Signal()
    storageDetailsChanged = Signal()
    appsChanged = Signal()
    firmwareChanged = Signal()
    processorPowerChanged = Signal()
    displayChanged = Signal()
    connectivityChanged = Signal()
    audioChanged = Signal()
    appearanceChanged = Signal()
    inputChanged = Signal()

    def __init__(self):
        super().__init__()

        self._cpu = -1
        self._ram_percent = -1
        self._ram_used = -1.0
        self._gpu = "Unknown"
        self._power = "Unknown"
        self._action_error = ""
        self._supported_power_profiles = set()

        self._battery_present = False
        self._battery_percent = -1
        self._battery_status = "Unavailable"
        self._battery_energy_now_wh = -1.0
        self._battery_energy_full_wh = -1.0
        self._battery_energy_design_wh = -1.0
        self._battery_health_percent = -1.0
        self._battery_power_w = -1.0
        self._battery_time_remaining_minutes = -1
        self._battery_charge_limit_percent = -1
        self._external_power_online = -1

        self._graphics_mode = "Unknown"
        self._graphics_configured_mode = "Unknown"
        self._graphics_requested_mode = ""
        self._graphics_transition_pending = False
        self._graphics_transition_status = ""
        self._graphics_provider = "Unknown"
        self._graphics_devices = "No GPUs detected"
        self._graphics_offload = False
        self._graphics_switch_provider = ""
        self._graphics_reboot_required = False
        self._supports_integrated_graphics = False
        self._supports_hybrid_graphics = False
        self._supports_discrete_graphics = False

        self._profile_dir = Path(
            "/usr/share/iulinux/profiles"
        )
        self._profile_state_dir = Path(
            "/var/lib/iulinux/profiles"
        )

        self._profiles = []
        self._profiles_json = "[]"

        self._profile_busy = False
        self._profile_operation_id = ""
        self._profile_operation_action = ""
        self._profile_message = ""
        self._profile_output = ""

        self._storage_total_gib = -1.0
        self._storage_used_gib = -1.0
        self._storage_free_gib = -1.0
        self._storage_percent = -1
        self._storage_drive_count = 0

        self._storage_status_helper = Path(
            "/usr/lib/iulinux/iulinux-storage-status"
        )
        self._storage_details_json = "{}"

        self._apps_status_helper = Path(
            "/usr/lib/iulinux/iulinux-apps-status"
        )
        self._apps_json = "{}"

        self._firmware_status_helper = Path(
            "/usr/lib/iulinux/iulinux-firmware-status"
        )
        self._firmware_json = "{}"

        self._processor_power_helper = Path(
            "/usr/lib/iulinux/iulinux-processor-power-status"
        )
        self._processor_power_json = "{}"

        self._display_status_helper = Path(
            "/usr/lib/iulinux/iulinux-display-status"
        )
        self._display_json = "{}"

        self._connectivity_status_helper = Path(
            "/usr/lib/iulinux/iulinux-connectivity-status"
        )
        self._connectivity_json = "{}"

        self._audio_status_helper = Path(
            "/usr/lib/iulinux/iulinux-audio-status"
        )
        self._audio_json = "{}"

        self._appearance_status_helper = Path(
            "/usr/lib/iulinux/iulinux-appearance-status"
        )
        self._appearance_json = "{}"

        self._input_status_helper = Path(
            "/usr/lib/iulinux/iulinux-input-status"
        )
        self._input_json = "{}"

        self._processor_power_policy_helper = Path(
            "/usr/lib/iulinux/iulinux-processor-power-policy"
        )
        self._processor_power_policy_json = "{}"

        self._processor_power_control_helper = Path(
            "/usr/lib/iulinux/iulinux-processor-power-control"
        )


        self._apps_process = QProcess(self)
        self._apps_process.finished.connect(
            self._on_apps_finished
        )
        self._apps_process.errorOccurred.connect(
            self._on_apps_error
        )

        self._apps_watchdog = QTimer(self)
        self._apps_watchdog.setSingleShot(True)
        self._apps_watchdog.setInterval(12000)
        self._apps_watchdog.timeout.connect(
            self._apps_process.kill
        )


        self._firmware_process = QProcess(self)
        self._firmware_process.finished.connect(
            self._on_firmware_finished
        )
        self._firmware_process.errorOccurred.connect(
            self._on_firmware_error
        )

        self._firmware_watchdog = QTimer(self)
        self._firmware_watchdog.setSingleShot(True)
        self._firmware_watchdog.setInterval(20000)
        self._firmware_watchdog.timeout.connect(
            self._firmware_process.kill
        )

        self._profile_process = QProcess(self)
        self._profile_process.setProcessChannelMode(
            QProcess.ProcessChannelMode.MergedChannels
        )
        self._profile_process.readyReadStandardOutput.connect(
            self._onProfileOutput
        )
        self._profile_process.finished.connect(
            self._onProfileFinished
        )
        self._profile_process.errorOccurred.connect(
            self._onProfileProcessError
        )

        self.refreshProfiles()
        self.refreshPowerProfiles()
        self.refreshProcessorPower()
        self.refreshProcessorPowerPolicy()
        self.refreshDisplay()
        self.refreshConnectivity()
        self.refreshAudio()
        self.refreshAppearance()
        self.refreshInput()
        self.refreshGraphics()

        self._timer = QTimer(self)
        self._timer.setInterval(1500)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

        self._graphics_timer = QTimer(self)
        self._graphics_timer.setInterval(5000)
        self._graphics_timer.timeout.connect(self.refreshGraphics)
        self._graphics_timer.start()

        # Storage changes far less often than performance telemetry.
        # Keep this deliberately cheap and infrequent.
        self._storage_timer = QTimer(self)
        self._storage_timer.setInterval(30000)
        self._storage_timer.timeout.connect(self.refreshStorage)
        self._storage_timer.timeout.connect(self.refreshStorageDetails)
        self._storage_timer.start()

        self._apps_timer = QTimer(self)
        self._apps_timer.setInterval(60000)
        self._apps_timer.timeout.connect(
            self.refreshApps
        )
        self._apps_timer.start()

        self._firmware_timer = QTimer(self)
        self._firmware_timer.setInterval(
            300000
        )
        self._firmware_timer.timeout.connect(
            self.refreshFirmware
        )
        self._firmware_timer.start()

        # Processor limits may be changed by firmware, another
        # power-policy service, or an external administration tool.
        # Keep the Settings view fresh without high-frequency polling.
        self._processor_power_timer = QTimer(self)
        self._processor_power_timer.setInterval(10000)
        self._processor_power_timer.timeout.connect(
            self.refreshProcessorPower
        )
        self._processor_power_timer.start()

        self._display_timer = QTimer(self)
        self._display_timer.setInterval(5000)
        self._display_timer.timeout.connect(
            self.refreshDisplay
        )
        self._display_timer.start()

        self._connectivity_timer = QTimer(self)
        self._connectivity_timer.setInterval(5000)
        self._connectivity_timer.timeout.connect(
            self.refreshConnectivity
        )
        self._connectivity_timer.start()

        self._audio_timer = QTimer(self)
        self._audio_timer.setInterval(5000)
        self._audio_timer.timeout.connect(
            self.refreshAudio
        )
        self._audio_timer.start()

        self._appearance_timer = QTimer(self)
        self._appearance_timer.setInterval(10000)
        self._appearance_timer.timeout.connect(
            self.refreshAppearance
        )
        self._appearance_timer.start()

        self._input_timer = QTimer(self)
        self._input_timer.setInterval(10000)
        self._input_timer.timeout.connect(
            self.refreshInput
        )
        self._input_timer.start()

        self.refreshStorage()
        self.refreshStorageDetails()
        self.refreshApps()
        self.refreshFirmware()
        self.refresh()

    @Property(int, notify=telemetryChanged)
    def cpuPercent(self):
        return self._cpu

    @Property(int, notify=telemetryChanged)
    def ramPercent(self):
        return self._ram_percent

    @Property(float, notify=telemetryChanged)
    def ramUsedGiB(self):
        return self._ram_used

    @Property(str, notify=telemetryChanged)
    def gpuText(self):
        return self._gpu

    @Property(str, notify=telemetryChanged)
    def powerMode(self):
        return self._power

    @Property(str, constant=True)
    def hostname(self):
        return platform.node()

    @Property(str, constant=True)
    def kernel(self):
        return platform.release()

    @Property(str, constant=True)
    def architecture(self):
        return platform.machine()

    @Property(str, constant=True)
    def hardwareSummaryJson(self):
        data = {
            "processor": "Unavailable",
            "cores": 0,
            "threads": os.cpu_count() or 0,
            "memory": "Unavailable",
            "gpus": [],
        }

        try:
            lines = Path("/proc/cpuinfo").read_text(
                errors="replace"
            ).splitlines()

            for line in lines:
                if ":" not in line:
                    continue
                key, value = line.split(":", 1)
                if key.strip() == "model name":
                    data["processor"] = value.strip()
                    break
        except OSError:
            pass

        try:
            siblings = set()
            cpu_root = Path("/sys/devices/system/cpu")

            for path in cpu_root.glob(
                "cpu[0-9]*/topology/thread_siblings_list"
            ):
                value = path.read_text().strip()
                if value:
                    siblings.add(value)

            data["cores"] = len(siblings)
        except OSError:
            pass

        try:
            for line in Path(
                "/proc/meminfo"
            ).read_text().splitlines():
                if line.startswith("MemTotal:"):
                    kib = int(line.split()[1])
                    data["memory"] = (
                        f"{kib / 1048576:.1f} GiB"
                    )
                    break
        except (OSError, ValueError):
            pass

        try:
            result = subprocess.run(
                ["lspci", "-mm"],
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
                env={**os.environ, "LC_ALL": "C"},
            )

            if result.returncode == 0:
                classes = {
                    "VGA compatible controller",
                    "3D controller",
                    "Display controller",
                }

                for line in result.stdout.splitlines():
                    fields = shlex.split(line)

                    if (
                        len(fields) >= 4
                        and fields[1] in classes
                    ):
                        name = (
                            fields[2] + " " + fields[3]
                        ).strip()

                        data["gpus"].append(name)

        except (OSError, ValueError, subprocess.SubprocessError):
            pass

        return json.dumps(data)

    def _readOsRelease(self):
        values = {}

        try:
            for line in Path(
                "/etc/os-release"
            ).read_text().splitlines():
                if "=" not in line:
                    continue

                key, value = line.split("=", 1)

                values[key] = (
                    value.strip()
                    .strip('"')
                )
        except Exception:
            pass

        return values

    def _packageVersion(self, package_name):
        try:
            result = subprocess.run(
                [
                    "dpkg-query",
                    "-W",
                    "-f=${Version}",
                    package_name,
                ],
                capture_output=True,
                text=True,
                timeout=1.0,
                check=False,
            )

            if result.returncode == 0:
                value = result.stdout.strip()

                if value:
                    return value
        except Exception:
            pass

        return "Not installed"

    @Property(str, constant=True)
    def iulinuxVersion(self):
        values = self._readOsRelease()

        return values.get(
            "PRETTY_NAME",
            values.get(
                "NAME",
                "IULinux",
            ),
        )

    @Property(str, constant=True)
    def iulinuxRelease(self):
        values = self._readOsRelease()

        return values.get(
            "VERSION",
            values.get(
                "VERSION_ID",
                "Development",
            ),
        )

    @Property(str, constant=True)
    def baseSystem(self):
        values = self._readOsRelease()

        version = values.get(
            "UBUNTU_VERSION_ID",
            "",
        )

        if version:
            return "Ubuntu " + version

        return "Ubuntu"

    @Property(str, constant=True)
    def architectureFriendly(self):
        architecture = platform.machine()

        names = {
            "x86_64": "64-bit PC",
            "amd64": "64-bit PC",
            "aarch64": "64-bit ARM",
            "arm64": "64-bit ARM",
        }

        return names.get(
            architecture,
            architecture,
        )

    @Property(str, constant=True)
    def desktopPackageVersion(self):
        return self._packageVersion(
            "iulinux-desktop"
        )

    @Property(str, constant=True)
    def systemPackageVersion(self):
        return self._packageVersion(
            "iulinux-system"
        )

    @Property(str, notify=actionErrorChanged)
    def actionError(self):
        return self._action_error

    @Property(str, notify=profilesChanged)
    def profilesJson(self):
        return self._profiles_json

    @Property(bool, notify=profileOperationChanged)
    def profileBusy(self):
        return self._profile_busy

    @Property(str, notify=profileOperationChanged)
    def profileOperationId(self):
        return self._profile_operation_id

    @Property(str, notify=profileOperationChanged)
    def profileOperationAction(self):
        return self._profile_operation_action

    @Property(str, notify=profileOperationChanged)
    def profileMessage(self):
        return self._profile_message

    @Property(str, notify=profileOperationChanged)
    def profileOutput(self):
        return self._profile_output

    @Property(str, notify=inputChanged)
    def inputJson(self):
        return self._input_json

    @Property(str, notify=appearanceChanged)
    def appearanceJson(self):
        return self._appearance_json

    @Property(str, notify=audioChanged)
    def audioJson(self):
        return self._audio_json

    @Property(str, notify=connectivityChanged)
    def connectivityJson(self):
        return self._connectivity_json

    @Property(str, notify=displayChanged)
    def displayJson(self):
        return self._display_json

    @Property(str, notify=processorPowerChanged)
    def processorPowerJson(self):
        return self._processor_power_json

    @Property(str, notify=processorPowerChanged)
    def processorPowerPolicyJson(self):
        return self._processor_power_policy_json

    def _processorPowerObject(self):
        try:
            report = json.loads(
                self._processor_power_json
            )

            if isinstance(
                report,
                dict,
            ):
                return report

        except Exception:
            pass

        return {}

    def _processorPowerDetectedRangeValue(
        self,
        key,
        field,
    ):
        report = (
            self._processorPowerObject()
        )

        ranges = report.get(
            "control_ranges",
            {},
        )

        item = ranges.get(
            key,
            {},
        )

        try:
            return float(
                item.get(
                    field,
                    -1,
                )
            )
        except Exception:
            return -1.0

    def _processorPowerPolicyObject(self):
        try:
            report = json.loads(
                self._processor_power_policy_json
            )

            if isinstance(
                report,
                dict,
            ):
                return report

        except Exception:
            pass

        return {}

    @Property(str, notify=processorPowerChanged)
    def processorPowerValidation(self):
        report = (
            self._processorPowerPolicyObject()
        )

        status = report.get(
            "policy_status",
            "",
        )

        labels = {
            "validated":
                "Validated",
            "experimental":
                "Experimental",
            "unvalidated":
                "Not validated",
            "firmware-unverified":
                "Firmware not tested",
            "ambiguous-policy":
                "Policy conflict",
            "no-capability":
                "Unavailable",
            "unavailable":
                "Unavailable",
        }

        return labels.get(
            status,
            "Unavailable",
        )

    @Property(str, notify=processorPowerChanged)
    def processorPowerFirmware(self):
        report = (
            self._processorPowerPolicyObject()
        )

        if (
            report.get(
                "policy_status"
            )
            in {
                "no-capability",
                "unavailable",
            }
        ):
            return "Unavailable"

        if not report.get(
            "policy_match",
            False,
        ):
            return "Not tested"

        return (
            "Tested"
            if report.get(
                "firmware_validated",
                False,
            )
            else "Not tested"
        )

    @Property(str, notify=processorPowerChanged)
    def processorPowerControls(self):
        if (
            self._processorPowerSessionControlObject()
        ):
            return "Session only"

        report = (
            self._processorPowerPolicyObject()
        )

        permissions = report.get(
            "effective_permissions",
            {},
        )

        return (
            "Authorized"
            if permissions.get(
                "controls",
                False,
            )
            else "Locked"
        )

    @Property(str, notify=processorPowerChanged)
    def processorPowerPolicyTitle(self):
        report = (
            self._processorPowerPolicyObject()
        )

        title = report.get(
            "policy_title"
        )

        if title:
            return str(title)

        if report.get(
            "capability_detected",
            False,
        ):
            return "No matching policy"

        return "Unavailable"

    @Property(str, notify=processorPowerChanged)
    def processorPowerPolicyNote(self):
        report = (
            self._processorPowerPolicyObject()
        )

        notes = report.get(
            "notes",
            [],
        )

        if (
            isinstance(
                notes,
                list,
            )
            and notes
        ):
            return str(
                notes[0]
            )

        return ""

    def _processorPowerSessionControlObject(self):
        report = (
            self._processorPowerPolicyObject()
        )

        if not report.get(
            "policy_match",
            False,
        ):
            return {}

        if not report.get(
            "firmware_validated",
            False,
        ):
            return {}

        policy = report.get(
            "policy"
        )

        if not isinstance(
            policy,
            dict,
        ):
            return {}

        control = policy.get(
            "session_control"
        )

        if not isinstance(
            control,
            dict,
        ):
            return {}

        if not control.get(
            "development_enabled",
            False,
        ):
            return {}

        if control.get(
            "persistence",
            True,
        ):
            return {}

        return control

    @Property(bool, notify=processorPowerChanged)
    def processorPowerSessionControlAvailable(self):
        if not self._processorPowerSessionControlObject():
            return False

        pl1_min = (
            self._processorPowerCustomMinimum(
                "pl1_w"
            )
        )

        pl2_min = (
            self._processorPowerCustomMinimum(
                "pl2_w"
            )
        )

        pl1_max = (
            self._processorPowerDetectedRangeValue(
                "pl1_w",
                "max_w",
            )
        )

        pl2_max = (
            self._processorPowerDetectedRangeValue(
                "pl2_w",
                "max_w",
            )
        )

        return (
            pl1_min > 0
            and pl2_min > 0
            and pl1_max >= pl1_min
            and pl2_max >= pl2_min
        )

    def _processorPowerRecommendedValue(
        self,
        key,
    ):
        control = (
            self._processorPowerSessionControlObject()
        )

        recommended = control.get(
            "recommended",
            {},
        )

        try:
            return float(
                recommended.get(
                    key,
                    -1,
                )
            )
        except Exception:
            return -1.0

    def _processorPowerCustomValue(
        self,
        role,
        key,
    ):
        control = (
            self._processorPowerSessionControlObject()
        )

        custom = control.get(
            "custom",
            {},
        )

        spec = custom.get(
            role,
            {},
        )

        try:
            return float(
                spec.get(
                    key,
                    -1,
                )
            )
        except Exception:
            return -1.0

    def _processorPowerCustomMinimum(
        self,
        key,
    ):
        policy_minimum = (
            self._processorPowerCustomValue(
                key,
                "min",
            )
        )

        detected_minimum = (
            self._processorPowerDetectedRangeValue(
                key,
                "min_w",
            )
        )

        if detected_minimum > 0:
            if policy_minimum > 0:
                return max(
                    policy_minimum,
                    detected_minimum,
                )

            return detected_minimum

        return policy_minimum

    @Property(float, notify=processorPowerChanged)
    def processorPowerRecommendedPl1(self):
        return self._processorPowerRecommendedValue(
            "pl1_w"
        )

    @Property(float, notify=processorPowerChanged)
    def processorPowerRecommendedPl2(self):
        return self._processorPowerRecommendedValue(
            "pl2_w"
        )

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl1Min(self):
        return self._processorPowerCustomMinimum(
            "pl1_w"
        )

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl1Max(self):
        return self._processorPowerDetectedRangeValue(
            "pl1_w",
            "max_w",
        )

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl1Step(self):
        return self._processorPowerCustomValue(
            "pl1_w",
            "step",
        )

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl2Min(self):
        return self._processorPowerCustomMinimum(
            "pl2_w"
        )

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl2Max(self):
        return self._processorPowerDetectedRangeValue(
            "pl2_w",
            "max_w",
        )

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl2Step(self):
        return self._processorPowerCustomValue(
            "pl2_w",
            "step",
        )

    @Property(bool, notify=processorPowerChanged)
    def processorPowerAvailable(self):
        try:
            report = json.loads(
                self._processor_power_json
            )

            return bool(
                report.get(
                    "capability_detected",
                    False,
                )
            )

        except Exception:
            return False

    @Property(float, notify=storageChanged)
    def storageTotalGiB(self):
        return self._storage_total_gib

    @Property(float, notify=storageChanged)
    def storageUsedGiB(self):
        return self._storage_used_gib

    @Property(float, notify=storageChanged)
    def storageFreeGiB(self):
        return self._storage_free_gib

    @Property(int, notify=storageChanged)
    def storagePercent(self):
        return self._storage_percent

    @Property(int, notify=storageChanged)
    def storageDriveCount(self):
        return self._storage_drive_count

    @Property(str, notify=firmwareChanged)
    def firmwareJson(self):
        return self._firmware_json

    @Property(str, notify=appsChanged)
    def appsJson(self):
        return self._apps_json

    @Property(str, notify=storageDetailsChanged)
    def storageDetailsJson(self):
        return self._storage_details_json

    def _physicalDriveCount(self):
        root = Path("/sys/block")

        try:
            entries = list(root.iterdir())
        except Exception:
            return 0

        count = 0

        accepted_prefixes = (
            "nvme",
            "sd",
            "hd",
            "vd",
            "xvd",
            "mmcblk",
        )

        for entry in entries:
            name = entry.name

            if not name.startswith(
                accepted_prefixes
            ):
                continue

            try:
                sectors = int(
                    (
                        entry
                        / "size"
                    ).read_text().strip()
                )
            except Exception:
                sectors = 0

            if sectors > 0:
                count += 1

        return count

    @Slot()
    def refreshStorage(self):
        try:
            usage = shutil.disk_usage("/")

            gib = 1024 ** 3

            total = round(
                usage.total / gib,
                1,
            )

            used = round(
                usage.used / gib,
                1,
            )

            free = round(
                usage.free / gib,
                1,
            )

            percent = (
                round(
                    usage.used
                    / usage.total
                    * 100
                )
                if usage.total > 0
                else -1
            )

            drive_count = (
                self._physicalDriveCount()
            )

        except Exception:
            total = -1.0
            used = -1.0
            free = -1.0
            percent = -1
            drive_count = 0

        state = (
            total,
            used,
            free,
            percent,
            drive_count,
        )

        current = (
            self._storage_total_gib,
            self._storage_used_gib,
            self._storage_free_gib,
            self._storage_percent,
            self._storage_drive_count,
        )

        if state == current:
            return

        (
            self._storage_total_gib,
            self._storage_used_gib,
            self._storage_free_gib,
            self._storage_percent,
            self._storage_drive_count,
        ) = state

        self.storageChanged.emit()

    @Slot()
    def refreshFirmware(self):
        process = self._firmware_process

        if process.state() != QProcess.ProcessState.NotRunning:
            return

        self._firmware_watchdog.start()
        process.start(str(self._firmware_status_helper), [])

    def _on_firmware_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._firmware_watchdog.stop()
            self._publish_firmware_result(None)

    def _on_firmware_finished(self, exit_code, exit_status):
        self._firmware_watchdog.stop()

        output = None

        if (exit_code == 0
                and exit_status == QProcess.ExitStatus.NormalExit):
            output = bytes(
                self._firmware_process.readAllStandardOutput()
            ).decode("utf-8", errors="replace")

        self._publish_firmware_result(output)

    def _publish_firmware_result(self, output):
        report = {'schema_version': 1, 'available': False, 'provider': 'fwupd', 'service_version': '', 'device_count': 0, 'supported_device_count': 0, 'update_count': 0, 'updates': [], 'lvfs_enabled': False, 'lvfs_testing_enabled': False, 'enabled_remote_count': 0, 'metadata_state': 'unavailable', 'metadata_age_seconds': None, 'refresh_interval_seconds': None, 'metadata_fresh': None, 'remotes_trailing_output': False, 'query_error': ''}

        if output is not None:
            try:
                parsed = json.loads(output)
                if isinstance(parsed, dict):
                    report = parsed
            except (ValueError, TypeError):
                pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(",", ":"),
        )

        if serialized == self._firmware_json:
            return

        self._firmware_json = serialized
        self.firmwareChanged.emit()

    @Slot(str)
    def reviewFirmwareUpdate(
        self,
        component_id,
    ):
        component_id = str(
            component_id
        ).strip()

        if (
            not component_id
            or len(
                component_id
            ) > 180
            or not all(
                character.isalnum()
                or character
                in "._+-"
                for character
                in component_id
            )
        ):
            self._set_error(
                "Invalid firmware identifier"
            )
            return

        self._openDiscover(
            [
                "--application",
                "appstream://"
                + component_id,
            ]
        )

    @Slot()
    def refreshApps(self):
        process = self._apps_process

        if process.state() != QProcess.ProcessState.NotRunning:
            return

        self._apps_watchdog.start()
        process.start(str(self._apps_status_helper), [])

    def _on_apps_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._apps_watchdog.stop()
            self._publish_apps_result(None)

    def _on_apps_finished(self, exit_code, exit_status):
        self._apps_watchdog.stop()

        output = None

        if (exit_code == 0
                and exit_status == QProcess.ExitStatus.NormalExit):
            output = bytes(
                self._apps_process.readAllStandardOutput()
            ).decode("utf-8", errors="replace")

        self._publish_apps_result(output)

    def _publish_apps_result(self, output):
        report = {'schema_version': 1, 'catalog_available': False, 'catalog_components': 0, 'featured_count': 0, 'featured': [], 'updates': {'count': 0, 'iulinux_count': 0, 'packages': []}, 'reboot_required': False, 'discover_available': False, 'packagekit_expected': False, 'firmware_tool_available': False, 'catalog_provider': 'AppStream', 'transaction_provider': 'PackageKit', 'package_provider': 'APT', 'authorization_provider': 'Polkit'}

        if output is not None:
            try:
                parsed = json.loads(output)
                if isinstance(parsed, dict):
                    report = parsed
            except (ValueError, TypeError):
                pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(",", ":"),
        )

        if serialized == self._apps_json:
            return

        self._apps_json = serialized
        self.appsChanged.emit()

    def _openDiscover(self, arguments=None):
        command = [
            "/usr/bin/plasma-discover"
        ]

        if arguments:
            command.extend(
                arguments
            )

        try:
            subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            self._set_error(
                ""
            )

        except Exception as exc:
            self._set_error(
                str(exc)
            )

    @Slot()
    def openSoftwareCenter(self):
        self._openDiscover()

    @Slot(str)
    def searchSoftware(self, query):
        query = str(
            query
        ).strip()

        if not query:
            self._openDiscover()
            return

        if len(query) > 160:
            query = query[:160]

        self._openDiscover(
            [
                "--search",
                query,
            ]
        )

    @Slot(str)
    def openSoftwareCategory(self, category):
        allowed = {
            "Development",
            "Graphics",
            "AudioVideo",
            "Office",
            "Game",
        }

        category = str(
            category
        ).strip()

        if category not in allowed:
            self._set_error(
                "Unsupported software category"
            )
            return

        self._openDiscover(
            [
                "--category",
                category,
            ]
        )

    @Slot(str)
    def openSoftwareApplication(self, component_id):
        component_id = str(
            component_id
        ).strip()

        if (
            not component_id
            or len(component_id) > 180
            or not all(
                character.isalnum()
                or character
                in "._+-"
                for character
                in component_id
            )
        ):
            self._set_error(
                "Invalid application identifier"
            )
            return

        self._openDiscover(
            [
                "--application",
                "appstream://"
                + component_id,
            ]
        )

    @Slot()
    def refreshStorageDetails(self):
        report = {
            "schema_version": 1,
            "available": False,
            "provider": "Unavailable",
            "drive_count": 0,
            "removable_count": 0,
            "mounted_volume_count": 0,
            "drives": [],
        }

        try:
            result = subprocess.run(
                [
                    str(
                        self._storage_status_helper
                    )
                ],
                capture_output=True,
                text=True,
                timeout=5.0,
                check=False,
            )

            if result.returncode == 0:
                parsed = json.loads(
                    result.stdout
                )

                if isinstance(
                    parsed,
                    dict,
                ):
                    report = parsed

        except Exception:
            pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        if (
            serialized
            == self._storage_details_json
        ):
            return

        self._storage_details_json = (
            serialized
        )

        self.storageDetailsChanged.emit()

    def _openStorageKcm(
        self,
        module,
    ):
        try:
            subprocess.Popen(
                [
                    "kcmshell6",
                    module,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            self._set_error(
                ""
            )

        except Exception as exc:
            self._set_error(
                str(exc)
            )

    @Slot()
    def openBlockDevicesConfiguration(self):
        self._openStorageKcm(
            "kcm_block_devices"
        )

    @Slot()
    def openRemovableDevicesConfiguration(self):
        self._openStorageKcm(
            "kcm_device_automounter"
        )

    def _runProcessorPowerControl(
        self,
        arguments,
    ):
        if not self.processorPowerSessionControlAvailable:
            self._set_error(
                "Processor power changes are not "
                "available for this hardware policy."
            )
            return False

        try:
            result = subprocess.run(
                [
                    "/usr/bin/pkexec",
                    str(
                        self._processor_power_control_helper
                    ),
                    *arguments,
                ],
                capture_output=True,
                text=True,
                timeout=120.0,
                check=False,
            )

            if result.returncode != 0:
                message = (
                    result.stderr.strip()
                    or result.stdout.strip()
                )

                self._set_error(
                    message
                    or "Unable to change processor power limits"
                )

                self.refreshProcessorPower()
                self.refreshProcessorPowerPolicy()

                return False

            self._set_error("")

            self.refreshProcessorPower()
            self.refreshProcessorPowerPolicy()

            return True

        except subprocess.TimeoutExpired:
            self._set_error(
                "Processor power authentication timed out"
            )

        except Exception as exc:
            self._set_error(
                str(exc)
            )

        self.refreshProcessorPower()
        self.refreshProcessorPowerPolicy()

        return False

    @Slot(float, float)
    def setProcessorPowerLimits(
        self,
        pl1_w,
        pl2_w,
    ):
        pl1 = int(
            round(pl1_w)
        )

        pl2 = int(
            round(pl2_w)
        )

        self._runProcessorPowerControl(
            [
                "apply-custom",
                str(pl1),
                str(pl2),
            ]
        )

    @Slot()
    def restoreRecommendedProcessorPower(self):
        self._runProcessorPowerControl(
            [
                "apply-recommended",
            ]
        )

    @Slot()
    def refreshProcessorPowerPolicy(self):
        report = {
            "schema_version": 1,
            "read_only": True,
            "capability_detected": False,
            "policy_match": False,
            "policy_id": None,
            "policy_title": None,
            "policy_status": "unavailable",
            "firmware_validated": False,
            "effective_permissions": {
                "controls": False,
                "presets": False,
                "persistence": False,
            },
            "policy": None,
            "notes": [
                "Processor power validation information is unavailable."
            ],
        }

        try:
            result = subprocess.run(
                [
                    str(
                        self._processor_power_policy_helper
                    )
                ],
                capture_output=True,
                text=True,
                timeout=5.0,
                check=False,
            )

            if result.returncode == 0:
                parsed = json.loads(
                    result.stdout
                )

                if isinstance(
                    parsed,
                    dict,
                ):
                    report = parsed

        except Exception:
            pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        if (
            serialized
            == self._processor_power_policy_json
        ):
            return

        self._processor_power_policy_json = (
            serialized
        )

        self.processorPowerChanged.emit()

    @Slot()
    def refreshInput(self):
        report = {
            "schema_version": 1,
            "provider": "Linux input",
            "device_count": 0,
            "keyboard_count": 0,
            "mouse_count": 0,
            "touchpad_count": 0,
            "touchscreen_count": 0,
            "tablet_count": 0,
            "other_count": 0,
            "keyboard": {
                "layout": "",
                "model": "",
                "variant": "",
                "options": "",
            },
            "devices": [],
        }

        try:
            result = subprocess.run(
                [
                    str(
                        self._input_status_helper
                    )
                ],
                capture_output=True,
                text=True,
                timeout=4.0,
                check=False,
            )

            if result.returncode == 0:
                parsed = json.loads(
                    result.stdout
                )

                if isinstance(
                    parsed,
                    dict,
                ):
                    report = parsed

        except Exception:
            pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        if serialized == self._input_json:
            return

        self._input_json = serialized
        self.inputChanged.emit()

    def _openInputKcm(
        self,
        module,
    ):
        try:
            subprocess.Popen(
                [
                    "kcmshell6",
                    module,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            self._set_error(
                ""
            )

        except Exception as exc:
            self._set_error(
                str(exc)
            )

    @Slot()
    def openKeyboardConfiguration(self):
        self._openInputKcm(
            "kcm_keyboard"
        )

    @Slot()
    def openShortcutsConfiguration(self):
        self._openInputKcm(
            "kcm_keys"
        )

    @Slot()
    def openMouseConfiguration(self):
        self._openInputKcm(
            "kcm_mouse"
        )

    @Slot()
    def openTouchpadConfiguration(self):
        self._openInputKcm(
            "kcm_touchpad"
        )

    @Slot()
    def openTouchscreenConfiguration(self):
        self._openInputKcm(
            "kcm_touchscreen"
        )

    @Slot()
    def openTabletConfiguration(self):
        self._openInputKcm(
            "kcm_tablet"
        )

    @Slot()
    def refreshAppearance(self):
        report = {
            "schema_version": 1,
            "available": False,
            "provider": "Unavailable",
            "look_and_feel": "",
            "look_and_feel_available": False,
            "iulinux_theme": False,
            "color_scheme": "",
            "widget_style": "",
            "icon_theme": "",
            "cursor_theme": "",
            "plasma_theme": "",
            "font": "",
            "menu_font": "",
            "toolbar_font": "",
            "smallest_readable_font": "",
            "iulinux_wallpaper_available": False,
        }

        try:
            result = subprocess.run(
                [
                    str(
                        self._appearance_status_helper
                    )
                ],
                capture_output=True,
                text=True,
                timeout=4.0,
                check=False,
            )

            if result.returncode == 0:
                parsed = json.loads(
                    result.stdout
                )

                if isinstance(
                    parsed,
                    dict,
                ):
                    report = parsed

        except Exception:
            pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        if (
            serialized
            == self._appearance_json
        ):
            return

        self._appearance_json = (
            serialized
        )

        self.appearanceChanged.emit()

    def _openAppearanceKcm(
        self,
        module,
    ):
        try:
            subprocess.Popen(
                [
                    "kcmshell6",
                    module,
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            self._set_error(
                ""
            )

        except Exception as exc:
            self._set_error(
                str(exc)
            )

    @Slot()
    def openGlobalThemeConfiguration(self):
        self._openAppearanceKcm(
            "kcm_lookandfeel"
        )

    @Slot()
    def openColorsConfiguration(self):
        self._openAppearanceKcm(
            "kcm_colors"
        )

    @Slot()
    def openIconsConfiguration(self):
        self._openAppearanceKcm(
            "kcm_icons"
        )

    @Slot()
    def openFontsConfiguration(self):
        self._openAppearanceKcm(
            "kcm_fonts"
        )

    @Slot()
    def openWallpaperConfiguration(self):
        self._openAppearanceKcm(
            "kcm_wallpaper"
        )

    @Slot()
    def openDesktopEffectsConfiguration(self):
        self._openAppearanceKcm(
            "kcm_kwin_effects"
        )

    @Slot()
    def openWindowDecorationConfiguration(self):
        self._openAppearanceKcm(
            "kcm_kwindecoration"
        )

    @Slot()
    def refreshAudio(self):
        report = {
            "schema_version": 1,
            "available": False,
            "provider": "Unavailable",
            "server_name": "",
            "default_sink_name": "",
            "default_source_name": "",
            "output_count": 0,
            "input_count": 0,
            "default_output": None,
            "default_input": None,
            "outputs": [],
            "inputs": [],
        }

        try:
            result = subprocess.run(
                [
                    str(
                        self._audio_status_helper
                    )
                ],
                capture_output=True,
                text=True,
                timeout=4.0,
                check=False,
            )

            if result.returncode == 0:
                parsed = json.loads(
                    result.stdout
                )

                if isinstance(
                    parsed,
                    dict,
                ):
                    report = parsed

        except Exception:
            pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        if serialized == self._audio_json:
            return

        self._audio_json = serialized

        self.audioChanged.emit()

    @Slot()
    def openAudioConfiguration(self):
        try:
            subprocess.Popen(
                [
                    "kcmshell6",
                    "kcm_pulseaudio",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            self._set_error(
                ""
            )

        except Exception as exc:
            self._set_error(
                str(exc)
            )

    @Slot()
    def refreshConnectivity(self):
        report = {
            "schema_version": 1,
            "network_provider": "Unavailable",
            "network_manager_available": False,
            "wifi_available": False,
            "wifi_enabled": None,
            "network_devices": [],
            "primary_network": None,
            "bluetooth_provider": "Unavailable",
            "bluetooth": {
                "available": False,
                "controller": "",
                "name": "",
                "powered": None,
                "discoverable": None,
                "soft_blocked": None,
                "hard_blocked": None,
                "connected_count": 0,
                "connected_devices": [],
            },
        }

        try:
            result = subprocess.run(
                [
                    str(
                        self._connectivity_status_helper
                    )
                ],
                capture_output=True,
                text=True,
                timeout=4.0,
                check=False,
            )

            if result.returncode == 0:
                parsed = json.loads(
                    result.stdout
                )

                if isinstance(
                    parsed,
                    dict,
                ):
                    report = parsed

        except Exception:
            pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        if (
            serialized
            == self._connectivity_json
        ):
            return

        self._connectivity_json = (
            serialized
        )

        self.connectivityChanged.emit()

    @Slot()
    def openNetworkConfiguration(self):
        try:
            subprocess.Popen(
                [
                    "kcmshell6",
                    "kcm_networkmanagement",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            self._set_error(
                ""
            )

        except Exception as exc:
            self._set_error(
                str(exc)
            )

    @Slot()
    def openBluetoothConfiguration(self):
        try:
            subprocess.Popen(
                [
                    "kcmshell6",
                    "kcm_bluetooth",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            self._set_error(
                ""
            )

        except Exception as exc:
            self._set_error(
                str(exc)
            )

    @Slot()
    def refreshDisplay(self):
        report = {
            "schema_version": 1,
            "provider": "Unavailable",
            "session_data": False,
            "connected_count": 0,
            "outputs": [],
        }

        try:
            result = subprocess.run(
                [
                    str(
                        self._display_status_helper
                    )
                ],
                capture_output=True,
                text=True,
                timeout=4.0,
                check=False,
            )

            if result.returncode == 0:
                parsed = json.loads(
                    result.stdout
                )

                if isinstance(
                    parsed,
                    dict,
                ):
                    report = parsed

        except Exception:
            pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        if serialized == self._display_json:
            return

        self._display_json = serialized
        self.displayChanged.emit()

    @Slot()
    def openDisplayConfiguration(self):
        try:
            subprocess.Popen(
                [
                    "kcmshell6",
                    "kcm_kscreen",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )

            self._set_error(
                ""
            )

        except Exception as exc:
            self._set_error(
                str(exc)
            )

    @Slot()
    def refreshProcessorPower(self):
        report = {
            "schema_version": 1,
            "read_only": True,
            "capability_detected": False,
            "selected_domain": None,
            "domains": [],
            "vendor_backends": [],
            "notes": [
                "Processor power capability information is unavailable."
            ],
        }

        try:
            result = subprocess.run(
                [
                    str(
                        self._processor_power_helper
                    )
                ],
                capture_output=True,
                text=True,
                timeout=3.0,
                check=False,
            )

            if result.returncode == 0:
                parsed = json.loads(
                    result.stdout
                )

                if isinstance(
                    parsed,
                    dict,
                ):
                    report = parsed

        except Exception:
            pass

        serialized = json.dumps(
            report,
            sort_keys=True,
            separators=(
                ",",
                ":",
            ),
        )

        if (
            serialized
            == self._processor_power_json
        ):
            return

        self._processor_power_json = (
            serialized
        )

        self.processorPowerChanged.emit()

    @Property(bool, notify=powerProfilesChanged)
    def supportsSaver(self):
        return "power-saver" in self._supported_power_profiles

    @Property(bool, notify=powerProfilesChanged)
    def supportsBalanced(self):
        return "balanced" in self._supported_power_profiles

    @Property(bool, notify=powerProfilesChanged)
    def supportsPerformance(self):
        return "performance" in self._supported_power_profiles

    @Property(bool, notify=telemetryChanged)
    def batteryPresent(self):
        return self._battery_present

    @Property(int, notify=telemetryChanged)
    def batteryPercent(self):
        return self._battery_percent

    @Property(str, notify=telemetryChanged)
    def batteryStatus(self):
        return self._battery_status

    @Property(float, notify=telemetryChanged)
    def batteryEnergyNowWh(self):
        return self._battery_energy_now_wh

    @Property(float, notify=telemetryChanged)
    def batteryEnergyFullWh(self):
        return self._battery_energy_full_wh

    @Property(float, notify=telemetryChanged)
    def batteryEnergyDesignWh(self):
        return self._battery_energy_design_wh

    @Property(float, notify=telemetryChanged)
    def batteryHealthPercent(self):
        return self._battery_health_percent

    @Property(float, notify=telemetryChanged)
    def batteryPowerW(self):
        return self._battery_power_w

    @Property(int, notify=telemetryChanged)
    def batteryTimeRemainingMinutes(self):
        return self._battery_time_remaining_minutes

    @Property(int, notify=telemetryChanged)
    def batteryChargeLimitPercent(self):
        return self._battery_charge_limit_percent

    @Property(int, notify=telemetryChanged)
    def externalPowerOnline(self):
        return self._external_power_online

    @Property(str, notify=graphicsChanged)
    def graphicsMode(self):
        return self._graphics_mode

    @Property(str, notify=graphicsChanged)
    def graphicsConfiguredMode(self):
        return self._graphics_configured_mode

    @Property(str, notify=graphicsChanged)
    def graphicsRequestedMode(self):
        return self._graphics_requested_mode

    @Property(bool, notify=graphicsChanged)
    def graphicsTransitionPending(self):
        return self._graphics_transition_pending

    @Property(str, notify=graphicsChanged)
    def graphicsTransitionStatus(self):
        return self._graphics_transition_status

    @Property(str, notify=graphicsChanged)
    def graphicsProvider(self):
        return self._graphics_provider

    @Property(str, notify=graphicsChanged)
    def graphicsDevices(self):
        return self._graphics_devices

    @Property(bool, notify=graphicsChanged)
    def graphicsOffloadAvailable(self):
        return self._graphics_offload

    @Property(str, notify=graphicsChanged)
    def graphicsSwitchProvider(self):
        return self._graphics_switch_provider

    @Property(bool, notify=graphicsChanged)
    def graphicsRebootRequired(self):
        return self._graphics_reboot_required

    @Property(bool, notify=graphicsChanged)
    def supportsIntegratedGraphics(self):
        return self._supports_integrated_graphics

    @Property(bool, notify=graphicsChanged)
    def supportsHybridGraphics(self):
        return self._supports_hybrid_graphics

    @Property(bool, notify=graphicsChanged)
    def supportsDiscreteGraphics(self):
        return self._supports_discrete_graphics

    def _readProfileManifest(self, path):
        values = {}

        try:
            for raw_line in path.read_text().splitlines():
                line = raw_line.strip()

                if (
                    not line
                    or line.startswith("#")
                    or "=" not in line
                ):
                    continue

                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip()

                if (
                    len(value) >= 2
                    and value[0] == value[-1]
                    and value[0] in {'"', "'"}
                ):
                    value = value[1:-1]

                values[key] = value

        except Exception:
            return {}

        return values

    def _readProfileList(self, path):
        values = []

        try:
            for raw_line in path.read_text().splitlines():
                line = raw_line.split("#", 1)[0].strip()

                if line:
                    values.append(line)

        except Exception:
            pass

        return values

    def _profilePublicMetadata(
        self,
        profile_id,
        values,
    ):
        aliases = {
            "ai": (
                "AI & Machine Learning",
                "Build and run AI models locally with development and acceleration tools.",
            ),
            "cloud-devops": (
                "Cloud & DevOps",
                "Cloud infrastructure, automation, containers and deployment workflows.",
            ),
            "embedded": (
                "Embedded Engineering",
                "Build, flash, debug and communicate with embedded devices.",
            ),
            "fpga-digital-design": (
                "FPGA & Digital Design",
                "Design, simulate, synthesize and program FPGA and digital logic projects.",
            ),
            "gaming": (
                "Gaming",
                "Steam and performance tools for playing and tuning games.",
            ),
            "mobile-development": (
                "Mobile Development",
                "Android development, device debugging, flashing and device control.",
            ),
        }

        manifest_name = values.get(
            "PROFILE_NAME",
            profile_id.replace("-", " ").title(),
        )

        manifest_description = values.get(
            "PROFILE_DESCRIPTION",
            "Optional IULinux workstation tools.",
        )

        return aliases.get(
            profile_id,
            (
                manifest_name,
                manifest_description,
            ),
        )

    def _profileInstalled(self, profile_id):
        return (
            (
                self._profile_state_dir
                / profile_id
                / "installed"
            ).is_file()
            or (
                self._profile_state_dir
                / (profile_id + ".installed")
            ).is_file()
        )

    def _profileAddedPackageCount(self, profile_id):
        path = (
            self._profile_state_dir
            / profile_id
            / "packages-added"
        )

        if not path.is_file():
            return 0

        try:
            return len(
                [
                    line
                    for line in path.read_text().splitlines()
                    if line.strip()
                ]
            )
        except Exception:
            return 0

    def _profileDefinitionChanged(
        self,
        profile_id,
        packages,
        resolver,
    ):
        if resolver:
            return False

        if not self._profileInstalled(profile_id):
            return False

        requested = (
            self._profile_state_dir
            / profile_id
            / "packages-requested"
        )

        if not requested.is_file():
            return False

        try:
            recorded = {
                line.strip()
                for line in requested.read_text().splitlines()
                if line.strip()
            }

            current = {
                package.strip()
                for package in packages
                if package.strip()
            }

            return recorded != current

        except Exception:
            return False

    def _profileName(self, profile_id):
        for profile in self._profiles:
            if profile.get("id") == profile_id:
                return profile.get("name") or profile_id

        return profile_id

    @Slot()
    def refreshProfiles(self):
        profiles = []

        order = {
            "embedded": 10,
            "fpga-digital-design": 20,

            "ai": 30,
            "cloud-devops": 40,
            "mobile-development": 50,

            "cad-2d": 60,
            "parametric-design": 70,
            "interior-space-planning": 80,
            "3d-design-rendering": 90,

            "vector-graphics": 100,
            "image-editing": 110,
            "digital-painting": 120,
            "publishing": 130,

            "video-editing": 140,
            "media-tools": 150,
            "video-transcoding": 160,
            "photography": 170,
            "audio-editing": 180,

            "gaming": 190,
            "gaming-emulation": 195,

            "hermes-agent": 55,
            "android-security-research": 200,
            "penetration-testing": 210,

            "creative": 900,
        }

        try:
            manifests = sorted(
                self._profile_dir.glob(
                    "*/profile.conf"
                )
            )
        except Exception:
            manifests = []

        for manifest_path in manifests:
            values = self._readProfileManifest(
                manifest_path
            )

            profile_id = (
                values.get("PROFILE_ID")
                or manifest_path.parent.name
            )

            if not profile_id:
                continue

            public_name, public_description = (
                self._profilePublicMetadata(
                    profile_id,
                    values,
                )
            )

            packages = self._readProfileList(
                manifest_path.parent
                / "packages.list"
            )

            architectures = self._readProfileList(
                manifest_path.parent
                / "architectures.list"
            )

            resolver = (
                manifest_path.parent
                / "resolve-packages"
            ).is_file()

            installed = self._profileInstalled(
                profile_id
            )

            definition_changed = (
                self._profileDefinitionChanged(
                    profile_id,
                    packages,
                    resolver,
                )
            )

            profiles.append(
                {
                    "id": profile_id,
                    "name": public_name,
                    "manifestName": values.get(
                        "PROFILE_NAME",
                        public_name,
                    ),
                    "description": public_description,
                    "technicalDescription": values.get(
                        "PROFILE_DESCRIPTION",
                        "",
                    ),
                    "tier": values.get(
                        "PROFILE_TIER",
                        "optional",
                    ),
                    "parent": values.get(
                        "PROFILE_PARENT",
                        "",
                    ),
                    "category": values.get(
                        "PROFILE_CATEGORY",
                        "other",
                    ),
                    "hidden": (
                        values.get(
                            "PROFILE_HIDDEN",
                            "false",
                        ).lower()
                        == "true"
                    ),
                    "installed": installed,
                    "definitionChanged":
                        definition_changed,
                    "packageCount": len(packages),
                    "packagesText": (
                        ", ".join(packages)
                        if packages
                        else "No explicit packages"
                    ),
                    "architecturesText": (
                        ", ".join(architectures)
                        if architectures
                        else "Native architecture"
                    ),
                    "dynamicPackages": resolver,
                    "addedPackageCount":
                        self._profileAddedPackageCount(
                            profile_id
                        ),
                }
            )

        profiles.sort(
            key=lambda item: (
                order.get(item["id"], 1000),
                item["name"].lower(),
            )
        )

        encoded = json.dumps(
            profiles,
            ensure_ascii=False,
        )

        if encoded == self._profiles_json:
            self._profiles = profiles
            return

        self._profiles = profiles
        self._profiles_json = encoded
        self.profilesChanged.emit()

    def _startProfileOperation(
        self,
        action,
        profile_id,
    ):
        if self._profile_busy:
            return

        profile_ids = {
            profile.get("id")
            for profile in self._profiles
        }

        if profile_id not in profile_ids:
            self._profile_message = (
                "Unknown workstation profile."
            )
            self.profileOperationChanged.emit()
            return

        if action not in {
            "install",
            "remove",
        }:
            self._profile_message = (
                "Unsupported profile action."
            )
            self.profileOperationChanged.emit()
            return

        installed = self._profileInstalled(
            profile_id
        )

        if action == "install" and installed:
            self._profile_message = (
                self._profileName(profile_id)
                + " is already installed."
            )
            self.profileOperationChanged.emit()
            return

        if action == "remove" and not installed:
            self._profile_message = (
                self._profileName(profile_id)
                + " is not installed."
            )
            self.profileOperationChanged.emit()
            return

        self._profile_busy = True
        self._profile_operation_id = profile_id
        self._profile_operation_action = action
        self._profile_output = ""
        self._profile_message = ""

        self.profileOperationChanged.emit()

        self._profile_process.start(
            "/usr/bin/pkexec",
            [
                "/usr/bin/iulinux-profile",
                action,
                profile_id,
            ],
        )

    @Slot(str)
    def installProfile(self, profile_id):
        self._startProfileOperation(
            "install",
            profile_id,
        )

    @Slot(str)
    def removeProfile(self, profile_id):
        self._startProfileOperation(
            "remove",
            profile_id,
        )

    def _onProfileOutput(self):
        try:
            chunk = bytes(
                self._profile_process.readAllStandardOutput()
            ).decode(
                "utf-8",
                errors="replace",
            )
        except Exception:
            return

        if not chunk:
            return

        self._profile_output = (
            self._profile_output + chunk
        )[-12000:]

        self.profileOperationChanged.emit()

    def _onProfileProcessError(self, error):
        if not self._profile_busy:
            return

        if (
            self._profile_process.state()
            != QProcess.ProcessState.NotRunning
        ):
            return

        name = self._profileName(
            self._profile_operation_id
        )

        self._profile_busy = False
        self._profile_message = (
            "Unable to start the profile update for "
            + name
            + "."
        )

        self.profileOperationChanged.emit()
        self.refreshProfiles()

    def _onProfileFinished(
        self,
        exit_code,
        exit_status,
    ):
        if not self._profile_busy:
            return

        self._onProfileOutput()

        profile_id = self._profile_operation_id
        action = self._profile_operation_action
        name = self._profileName(profile_id)

        self._profile_busy = False

        if exit_code == 0:
            if action == "install":
                self._profile_message = (
                    name + " installed."
                )
            else:
                self._profile_message = (
                    name + " removed."
                )

        elif exit_code in {126, 127}:
            self._profile_message = (
                "The profile update was canceled "
                "or could not be authorized."
            )

        else:
            lines = [
                line.strip()
                for line
                in self._profile_output.splitlines()
                if line.strip()
                and not line.startswith(
                    "===="
                )
            ]

            detail = (
                lines[-1]
                if lines
                else "The profile engine returned an error."
            )

            self._profile_message = (
                "Unable to "
                + action
                + " "
                + name
                + ". "
                + detail
            )

        self.profileOperationChanged.emit()
        self.refreshProfiles()

    @Slot()
    def refreshPowerProfiles(self):
        supported = set()

        try:
            result = subprocess.run(
                ["powerprofilesctl", "list"],
                capture_output=True,
                text=True,
                timeout=2.0,
                check=False,
            )

            if result.returncode == 0:
                for raw_line in result.stdout.splitlines():
                    line = raw_line.strip()

                    if line.startswith("*"):
                        line = line[1:].strip()

                    if not line.endswith(":"):
                        continue

                    profile = line[:-1]

                    if profile in {
                        "power-saver",
                        "balanced",
                        "performance",
                    }:
                        supported.add(profile)

        except Exception:
            pass

        if supported != self._supported_power_profiles:
            self._supported_power_profiles = supported
            self.powerProfilesChanged.emit()

    def _set_error(self, text):
        if self._action_error == text:
            return

        self._action_error = text
        self.actionErrorChanged.emit()

    @Slot()
    def refresh(self):
        try:
            result = subprocess.run(
                ["/usr/lib/iulinux/iulinux-performance-status"],
                capture_output=True,
                text=True,
                timeout=1.0,
                check=False,
            )

            if result.returncode != 0:
                return

            data = json.loads(result.stdout)

            self._cpu = data.get("cpu_percent", -1)
            self._ram_percent = data.get("ram_percent", -1)
            self._ram_used = data.get("ram_used_gib", -1.0)
            self._gpu = data.get("gpu", "Unknown")
            self._power = data.get("power", "Unknown")

            battery = data.get("battery") or {}

            def numeric(name, fallback):
                value = battery.get(name)

                if isinstance(value, (int, float)):
                    return value

                return fallback

            self._battery_present = bool(
                battery.get("present", False)
            )
            self._battery_percent = int(
                numeric("percent", -1)
            )
            self._battery_status = str(
                battery.get("status") or "Unavailable"
            )
            self._battery_energy_now_wh = float(
                numeric("energy_now_wh", -1.0)
            )
            self._battery_energy_full_wh = float(
                numeric("energy_full_wh", -1.0)
            )
            self._battery_energy_design_wh = float(
                numeric("energy_design_wh", -1.0)
            )
            self._battery_health_percent = float(
                numeric("health_percent", -1.0)
            )
            self._battery_power_w = float(
                numeric("power_w", -1.0)
            )
            self._battery_time_remaining_minutes = int(
                numeric("time_remaining_minutes", -1)
            )
            self._battery_charge_limit_percent = int(
                numeric("charge_limit_percent", -1)
            )

            external_power = data.get("external_power_online")

            if external_power is None:
                self._external_power_online = -1
            else:
                self._external_power_online = (
                    1 if bool(external_power) else 0
                )

            self.telemetryChanged.emit()

        except Exception:
            pass

    @Slot()
    def refreshGraphics(self):
        try:
            result = subprocess.run(
                ["/usr/lib/iulinux/iulinux-graphics-status"],
                capture_output=True,
                text=True,
                timeout=2.0,
                check=False,
            )

            if result.returncode != 0:
                return

            data = json.loads(result.stdout)

            switcheroo = data.get("switcheroo", {})
            switcheroo_gpus = switcheroo.get("gpus", [])

            device_names = []

            for gpu in switcheroo_gpus:
                name = str(gpu.get("name", "")).strip()

                if name and name not in device_names:
                    device_names.append(name)

            if not device_names:
                for gpu in data.get("drm_devices", []):
                    vendor = str(gpu.get("vendor", "GPU"))
                    driver = str(gpu.get("driver", "")).strip()

                    label = vendor

                    if driver:
                        label += " (" + driver + ")"

                    if label not in device_names:
                        device_names.append(label)

            switching = data.get("mode_switching", {})

            new_values = (
                str(data.get("current_mode", "Unknown")),
                str(data.get("configured_mode") or "Unknown"),
                str(data.get("requested_mode") or ""),
                bool(data.get("transition_pending", False)),
                str(data.get("transition_status") or ""),
                str(data.get("provider", "Unknown")),
                "\n".join(device_names) or "No GPUs detected",
                bool(data.get("offload_available", False)),
                str(switching.get("provider") or ""),
                bool(switching.get("reboot_required", False)),
                bool(switching.get("integrated", False)),
                bool(switching.get("hybrid", False)),
                bool(switching.get("discrete", False)),
            )

            old_values = (
                self._graphics_mode,
                self._graphics_configured_mode,
                self._graphics_requested_mode,
                self._graphics_transition_pending,
                self._graphics_transition_status,
                self._graphics_provider,
                self._graphics_devices,
                self._graphics_offload,
                self._graphics_switch_provider,
                self._graphics_reboot_required,
                self._supports_integrated_graphics,
                self._supports_hybrid_graphics,
                self._supports_discrete_graphics,
            )

            if new_values == old_values:
                return

            (
                self._graphics_mode,
                self._graphics_configured_mode,
                self._graphics_requested_mode,
                self._graphics_transition_pending,
                self._graphics_transition_status,
                self._graphics_provider,
                self._graphics_devices,
                self._graphics_offload,
                self._graphics_switch_provider,
                self._graphics_reboot_required,
                self._supports_integrated_graphics,
                self._supports_hybrid_graphics,
                self._supports_discrete_graphics,
            ) = new_values

            self.graphicsChanged.emit()

        except Exception:
            pass

    @Slot(str)
    def setGraphicsMode(self, mode):
        allowed = {
            "Integrated": self._supports_integrated_graphics,
            "Hybrid": self._supports_hybrid_graphics,
            "Discrete": self._supports_discrete_graphics,
        }

        if mode not in allowed:
            self._set_error("Unsupported graphics mode")
            return

        if not allowed[mode]:
            self._set_error(
                mode + " graphics mode is not available on this system"
            )
            return

        try:
            result = subprocess.run(
                [
                    "/usr/bin/pkexec",
                    "/usr/lib/iulinux/iulinux-graphics-switch",
                    mode,
                ],
                capture_output=True,
                text=True,
                timeout=120.0,
                check=False,
            )

            if result.returncode != 0:
                message = result.stderr.strip() or result.stdout.strip()
                self._set_error(
                    message or "Unable to change graphics mode"
                )
                self.refreshGraphics()
                return

            self._set_error("")

            # Poll quickly for a few seconds after a mode request so
            # Settings follows real kernel/firmware state promptly,
            # while keeping relaxed 5 s polling during normal use.
            self._graphics_timer.setInterval(350)
            self.refreshGraphics()

            if (
                self._graphics_reboot_required
                and self._graphics_transition_pending
                and self._graphics_requested_mode == mode
            ):
                self.graphicsRestartPrompt.emit(mode)

            QTimer.singleShot(
                4000,
                self._restoreGraphicsPollInterval,
            )

        except subprocess.TimeoutExpired:
            self._set_error("Graphics mode authentication timed out")

        except Exception as exc:
            self._set_error(str(exc))

    @Slot()
    def rebootSystem(self):
        try:
            result = subprocess.run(
                [
                    "/usr/bin/systemctl",
                    "reboot",
                ],
                capture_output=True,
                text=True,
                timeout=15.0,
                check=False,
            )

            if result.returncode != 0:
                message = result.stderr.strip() or result.stdout.strip()
                self._set_error(
                    message or "Unable to restart the system"
                )
                return

            self._set_error("")

        except subprocess.TimeoutExpired:
            self._set_error("System restart request timed out")

        except Exception as exc:
            self._set_error(str(exc))

    @Slot()
    def _restoreGraphicsPollInterval(self):
        self._graphics_timer.setInterval(5000)

    @Slot(str)
    def setPowerMode(self, mode):
        allowed = {
            "Saver": "power-saver",
            "Balanced": "balanced",
            "Performance": "performance",
        }

        profile = allowed.get(mode)

        if profile is None:
            self._set_error("Unsupported power profile")
            return

        if profile not in self._supported_power_profiles:
            self._set_error(
                mode + " power mode is not available on this system"
            )
            return

        try:
            result = subprocess.run(
                ["powerprofilesctl", "set", profile],
                capture_output=True,
                text=True,
                timeout=3.0,
                check=False,
            )

            if result.returncode != 0:
                message = result.stderr.strip()
                self._set_error(
                    message or "Unable to change power profile"
                )
                return

            self._set_error("")
            self.refreshPowerProfiles()
            self.refresh()

        except Exception as exc:
            self._set_error(str(exc))



def _iulinux_page_from_arguments(argv):
    pages = {
        "overview": 0,
        "performance": 1,
        "graphics": 1,
        "display": 2,
        "power": 3,
        "battery": 3,
        "network": 4,
        "wifi": 4,
        "bluetooth": 4,
        "audio": 5,
        "appearance": 6,
        "desktop": 6,
        "input": 7,
        "storage": 8,
        "apps": 9,
        "updates": 9,
        "developer": 10,
        "profiles": 10,
        "security": 11,
        "about": 12,
    }

    clean_argv = [argv[0]]
    requested = "overview"
    index = 1

    while index < len(argv):
        arg = argv[index]

        if arg == "--page":
            if index + 1 >= len(argv):
                raise SystemExit(
                    "Missing value for --page"
                )
            requested = argv[index + 1]
            index += 2
            continue

        if arg.startswith("--page="):
            requested = arg.split("=", 1)[1]
            index += 1
            continue

        clean_argv.append(arg)
        index += 1

    requested = requested.strip().lower()

    if requested not in pages:
        raise SystemExit(
            f"Unknown IULinux Settings page: {requested}"
        )

    return pages[requested], clean_argv


_iulinux_initial_page, _iulinux_qt_argv = (
    _iulinux_page_from_arguments(sys.argv)
)

app = QGuiApplication(_iulinux_qt_argv)

app.setApplicationName("IULinux Settings")
app.setOrganizationName("IULinux")
app.setDesktopFileName("com.iulinux.Settings")

backend = SystemBackend()

engine = QQmlApplicationEngine()
engine.rootContext().setContextProperty("systemBackend", backend)
engine.rootContext().setContextProperty(
    "iulinuxInitialPage", _iulinux_initial_page
)

qml = QUrl.fromLocalFile(
    "/usr/lib/iulinux/settings/Main.qml"
)

engine.load(qml)

if not engine.rootObjects():
    sys.exit(1)

sys.exit(app.exec())
