#!/usr/bin/python3

import hashlib
import json
import math
import os
import shlex
import platform
import shutil
import subprocess
import sys
import time
import tempfile
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    Property,
    QProcess,
    QSettings,
    QStandardPaths,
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
    kdeNavigationErrorChanged = Signal()
    powerProfilesChanged = Signal()
    powerAutomationChanged = Signal()
    powerAutomationOperationFinished = Signal(bool, str)
    asusProfileBusyChanged = Signal()
    asusProfileOperationFinished = Signal(bool, str)
    graphicsChanged = Signal()
    gpuLaunchChanged = Signal()
    graphicsHealthChanged = Signal()
    graphicsRestartPrompt = Signal(str)
    profilesChanged = Signal()
    profileOperationChanged = Signal()
    storageChanged = Signal()
    storageDetailsChanged = Signal()
    appsChanged = Signal()
    updatePolicyChanged = Signal()
    featureNotificationsChanged = Signal()
    dockMigrationChanged = Signal()
    dockMigrationFinished = Signal(str, bool)
    firmwareChanged = Signal()
    firmwareBusyChanged = Signal()
    processorPowerChanged = Signal()
    displayChanged = Signal()
    displayTrialChanged = Signal()
    connectivityChanged = Signal()
    audioChanged = Signal()
    appearanceChanged = Signal()
    inputChanged = Signal()
    systemHealthChanged = Signal()
    kernelStatusChanged = Signal()
    appearanceBackupChanged = Signal()

    def __init__(self):
        super().__init__()

        self._cpu = -1
        self._ram_percent = -1
        self._ram_used = -1.0
        self._gpu = "Unknown"
        self._power = "Unknown"
        self._action_error = ""
        self._supported_power_profiles = set()
        self._power_provider = {}
        self._manual_power_process = None
        self._asus_profile_process = None
        self._asus_profile_busy = False
        self._power_automation_config = Path('/etc/iulinux/power-automation.json')
        self._power_automation_script = Path('/usr/lib/iulinux/iulinux-power-automation')
        self._power_automation_writer = Path('/usr/lib/iulinux/iulinux-power-automation-configure')
        self._power_automation_json = '{}'
        self._power_automation_busy = False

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
        self._graphics_health_json = json.dumps({
            "probe_status": "not-checked",
            "message": "GPU Health has not run yet.",
            "devices": [],
        })
        self._gpu_launch_helper = Path("/usr/lib/iulinux/iulinux-gpu-launch")
        self._gpu_launch_json = json.dumps({
            "status": "not-checked",
            "devices": [],
            "apps": [],
            "message": "GPU selection has not been checked.",
        })
        self._gpu_launch_message = ""
        self._gpu_health_helper = Path("/usr/lib/iulinux/iulinux-gpu-health")
        self._gpu_health_timed_out = False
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
        self._kernel_status_json = "{}"
        self._kernel_status_process = None
        self._update_policy_json = "{}"
        self._update_policy_busy = False
        self._update_policy_process = None
        self._update_policy_message = ""
        self._dock_migration_json = "{}"
        self._dock_migration_process = None

        self._firmware_status_helper = Path(
            "/usr/lib/iulinux/iulinux-firmware-status"
        )
        self._firmware_json = "{}"
        self._firmware_report_at = 0.0
        self._firmware_busy = False

        self._processor_power_helper = Path(
            "/usr/lib/iulinux/iulinux-processor-power-status"
        )
        self._processor_power_json = "{}"

        self._display_status_helper = Path(
            "/usr/lib/iulinux/iulinux-display-status"
        )
        self._display_json = "{}"
        self._display_trial = None
        self._display_trial_log = None
        self._display_trial_offset = 0
        self._display_trial_buffer = b''
        self._display_trial_state = ''
        self._display_trial_message = ''
        self._display_trial_deadline = 0.0
        self._display_trial_timer = QTimer(self)
        self._display_trial_timer.setInterval(200)
        self._display_trial_timer.timeout.connect(self._pollDisplayTrial)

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
        self._firmware_watchdog.setInterval(55000)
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

        self._power_automation_process = QProcess(self)
        self._power_automation_process.setProcessChannelMode(
            QProcess.ProcessChannelMode.MergedChannels
        )
        self._power_automation_process.finished.connect(
            self._onPowerAutomationFinished
        )
        self._power_automation_process.errorOccurred.connect(
            self._onPowerAutomationProcessError
        )

        self._appearance_backups = '[]'
        self._appearance_backup_preview = '{}'
        self._appearance_backup_message = ''
        self._health_json = '{}'
        self._health_busy = False
        self._health_message = ''
        self._health_process = QProcess(self)
        self._health_process.finished.connect(self._healthFinished)
        self._health_process.errorOccurred.connect(self._healthError)
        self._health_watchdog = QTimer(self)
        self._health_watchdog.setSingleShot(True)
        self._health_watchdog.timeout.connect(self._health_process.kill)

        self._active_page = -1
        self._page_generation = 0
        self._kde_navigation_error = ""
        self._kde_processes = {}
        self._kde_process_timer = QTimer(self)
        self._kde_process_timer.setInterval(500)
        self._kde_process_timer.timeout.connect(self._pollKdeConfiguration)

        self._timer = QTimer(self)
        self._timer.setInterval(1500)
        self._timer.timeout.connect(self.refresh)

        self._power_automation_timer = QTimer(self)
        self._power_automation_timer.setInterval(10000)
        self._power_automation_timer.timeout.connect(
            self.refreshPowerAutomation
        )

        self._graphics_timer = QTimer(self)
        self._graphics_timer.setInterval(5000)
        self._graphics_timer.timeout.connect(self.refreshGraphics)

        # QProcess keeps Vulkan/NVIDIA probes off the UI thread.
        self._gpu_health_process = QProcess(self)
        self._gpu_health_process.finished.connect(self._onGpuHealthFinished)
        self._gpu_health_process.errorOccurred.connect(self._onGpuHealthError)
        self._gpu_health_watchdog = QTimer(self)
        self._gpu_health_watchdog.setSingleShot(True)
        self._gpu_health_watchdog.timeout.connect(self._onGpuHealthTimeout)
        self._gpu_health_timer = QTimer(self)
        self._gpu_health_timer.setInterval(60000)
        self._gpu_health_timer.timeout.connect(self.refreshGpuHealth)

        # Storage changes far less often than performance telemetry.
        # Keep this deliberately cheap and infrequent.
        self._storage_timer = QTimer(self)
        self._storage_timer.setInterval(30000)
        self._storage_timer.timeout.connect(self.refreshStorage)
        self._storage_timer.timeout.connect(self.refreshStorageDetails)

        self._apps_timer = QTimer(self)
        self._apps_timer.setInterval(60000)
        self._apps_timer.timeout.connect(
            self.refreshApps
        )

        self._firmware_timer = QTimer(self)
        self._firmware_timer.setInterval(
            300000
        )
        self._firmware_timer.timeout.connect(
            self.refreshFirmware
        )

        # Processor limits may be changed by firmware, another
        # power-policy service, or an external administration tool.
        # Keep the Settings view fresh without high-frequency polling.
        self._processor_power_timer = QTimer(self)
        self._processor_power_timer.setInterval(10000)
        self._processor_power_timer.timeout.connect(
            self.refreshProcessorPower
        )

        self._display_timer = QTimer(self)
        self._display_timer.setInterval(5000)
        self._display_timer.timeout.connect(
            self.refreshDisplay
        )

        self._connectivity_timer = QTimer(self)
        self._connectivity_timer.setInterval(5000)
        self._connectivity_timer.timeout.connect(
            self.refreshConnectivity
        )

        self._audio_timer = QTimer(self)
        self._audio_timer.setInterval(5000)
        self._audio_timer.timeout.connect(
            self.refreshAudio
        )

        self._appearance_timer = QTimer(self)
        self._appearance_timer.setInterval(10000)
        self._appearance_timer.timeout.connect(
            self.refreshAppearance
        )

        self._input_timer = QTimer(self)
        self._input_timer.setInterval(10000)
        self._input_timer.timeout.connect(
            self.refreshInput
        )

        # Timers remain stopped until a visible page is selected.

    @Slot(int)
    def setActivePage(self, page):
        if page != -1 and page not in range(15):
            return

        if page == self._active_page:
            return

        self._active_page = page
        self._page_generation += 1

        # Graphics needs responsive telemetry; overview and battery do not.
        self._timer.setInterval(1500 if page == 1 else 3000)

        timer_pages = (
            (self._timer, {0, 1, 3}),
            (self._power_automation_timer, {0, 1, 3}),
            (self._graphics_timer, {1}),
            (self._gpu_health_timer, {1}),
            (self._storage_timer, {8}),
            (self._apps_timer, {9}),
            (self._firmware_timer, {12}),
            (self._processor_power_timer, {3}),
            (self._display_timer, {2}),
            (self._connectivity_timer, {4}),
            (self._audio_timer, {5}),
            (self._appearance_timer, {6}),
            (self._input_timer, {7}),
        )

        for timer, pages in timer_pages:
            if page in pages:
                timer.start()
            else:
                timer.stop()

        page_refresh = {
            0: (
                self.refresh,
                self.refreshStorage,
                self.refreshPowerProfiles,
                self.refreshProfiles,
                self.refreshGraphics,
            ),
            1: (
                self.refreshGraphics,
                self.refreshGpuLauncher,
                self.refreshGpuHealth,
            ),
            2: (self.refreshDisplay,),
            3: (
                self.refreshPowerProfiles,
                self.refreshPowerAutomation,
                self.refreshProcessorPower,
                self.refreshProcessorPowerPolicy,
            ),
            4: (self.refreshConnectivity,),
            5: (self.refreshAudio,),
            6: (self.refreshAppearance,),
            7: (self.refreshInput,),
            8: (self.refreshStorage, self.refreshStorageDetails),
            9: (self.refreshApps,),
            10: (self.refreshProfiles,),
            11: (self.refreshFirmware,),
            12: (self.refreshFirmware,),
            13: (self.refreshSystemHealth,),
            14: (self.refreshAppearanceBackups,),
        }

        self._queuePageRefresh(page_refresh.get(page, ()))

    def _queuePageRefresh(self, callbacks):
        generation = self._page_generation
        for callback in callbacks:
            def run_if_current(callback=callback, generation=generation):
                if self._active_page >= 0 and self._page_generation == generation:
                    callback()
            QTimer.singleShot(0, run_if_current)

    @Property(bool, notify=asusProfileBusyChanged)
    def asusProfileBusy(self):
        return self._asus_profile_busy

    @Slot(str, str)
    def saveAsusProfiles(self, ac_profile, battery_profile):
        if self._asus_profile_busy:
            return
        try:
            provider = self._power_provider
            if provider.get('provider') != 'asus' or provider.get('owner') != 'asusd':
                raise ValueError('ASUS must be the sole active power provider')
            if not provider.get('native_cli_available'):
                raise ValueError('Native ASUS profile controls are unavailable')
            supported = provider.get('profiles') or []
            if ac_profile not in supported or battery_profile not in supported:
                raise ValueError('Unsupported ASUS profile requested')
            cfg = json.loads(self._power_automation_config.read_text(encoding='utf-8'))
            if cfg.get('enabled'):
                raise ValueError('Disable saved generic automation before editing ASUS presets')
            if self._manual_power_process is not None:
                raise RuntimeError('A power-mode change is still in progress')
        except (OSError, RuntimeError, ValueError) as exc:
            self._set_error(str(exc))
            self.asusProfileOperationFinished.emit(False, str(exc))
            return

        process = QProcess(self)
        self._asus_profile_process = process
        self._asus_profile_busy = True
        self.asusProfileBusyChanged.emit()
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)
        timed_out = {'value': False}

        def complete(message, success):
            if self._asus_profile_process is not process:
                return
            self._asus_profile_process = None
            self._asus_profile_busy = False
            self.asusProfileBusyChanged.emit()
            watchdog.stop()
            process.deleteLater()
            self._set_error('' if success else message)
            self.refreshPowerProfiles()
            self.refreshPowerAutomation()
            self.asusProfileOperationFinished.emit(success, message)

        def finished(code, exit_status):
            stderr = bytes(process.readAllStandardError()).decode('utf-8', errors='replace').strip()
            success = (not timed_out['value'] and code == 0
                       and exit_status == QProcess.ExitStatus.NormalExit)
            complete('ASUS presets updated' if success else
                     stderr or 'Unable to save ASUS profile presets', success)

        def failed(error):
            if error == QProcess.ProcessError.FailedToStart:
                complete(process.errorString(), False)

        def timeout():
            timed_out['value'] = True
            process.kill()

        process.finished.connect(finished)
        process.errorOccurred.connect(failed)
        watchdog.timeout.connect(timeout)
        # User-session QProcess: no pkexec and no root-owned daemon runs
        # Linuxbrew-installed code. asusd handles its own authorization.
        process.start(str(self._power_automation_script),
                      ['asus-set', ac_profile, battery_profile])
        watchdog.start(30000)

    @Property(str, notify=powerAutomationChanged)
    def powerAutomationJson(self):
        return self._power_automation_json

    @Property(bool, notify=powerAutomationChanged)
    def powerAutomationBusy(self):
        return self._power_automation_busy

    @Slot()
    def refreshPowerAutomation(self):
        if getattr(self, "_power_automation_probe_busy", False):
            return

        state = {
            "available": False,
            "error": "",
            "config": None,
            "status": None,
            "service_active": False,
            "operational": False,
        }

        def publish():
            rendered = json.dumps(
                state, sort_keys=True, separators=(",", ":")
            )
            if rendered != self._power_automation_json:
                self._power_automation_json = rendered
                self.powerAutomationChanged.emit()

        try:
            if (not self._power_automation_writer.is_file()
                    or not self._power_automation_script.is_file()):
                raise RuntimeError(
                    "Power automation components are not installed."
                )

            raw = self._power_automation_config.read_text(
                encoding="utf-8"
            )
            if len(raw.encode("utf-8")) > 4096:
                raise ValueError("Configuration too large")

            state["config"] = json.loads(raw)
            if not isinstance(state["config"], dict):
                raise ValueError("Configuration is not an object")

            state["available"] = True
        except Exception as exc:
            state["error"] = str(exc)
            publish()
            return

        self._power_automation_probe_busy = True
        pending = {"status", "service"}

        def completed(kind, exit_code, stdout, stderr):
            if kind not in pending:
                return

            if kind == "status":
                if exit_code == 0:
                    try:
                        state["status"] = json.loads(stdout)
                    except (ValueError, TypeError) as exc:
                        state["error"] = str(exc)
                else:
                    state["error"] = (
                        stderr.strip()
                        or "Power automation status failed"
                    )
            else:
                state["service_active"] = (
                    exit_code == 0 and stdout.strip() == "active"
                )

            pending.remove(kind)

            if not pending:
                self._power_automation_probe_busy = False
                status = state.get('status') or {}
                self._applyPowerProvider(status)
                state['available'] = bool(state['available'] and status.get('generic_writes'))
                state['operational'] = bool(state['available'] and state['service_active'] and state['config'].get('enabled'))
                if not state['available'] and not state['error']:
                    state['error'] = status.get('provider_reason') or 'No supported generic power provider'
                publish()

        def launch(kind, command, timeout_ms):
            process = QProcess(self)
            watchdog = QTimer(process)
            watchdog.setSingleShot(True)

            def finished(exit_code, exit_status):
                watchdog.stop()
                completed(
                    kind,
                    exit_code,
                    bytes(process.readAllStandardOutput()).decode(
                        "utf-8", errors="replace"
                    ),
                    bytes(process.readAllStandardError()).decode(
                        "utf-8", errors="replace"
                    ),
                )
                process.deleteLater()

            def failed(error):
                if error == QProcess.ProcessError.FailedToStart:
                    watchdog.stop()
                    completed(kind, -1, "", process.errorString())
                    process.deleteLater()

            process.finished.connect(finished)
            process.errorOccurred.connect(failed)
            watchdog.timeout.connect(process.kill)

            process.start(command[0], command[1:])
            watchdog.start(timeout_ms)

        launch(
            "status",
            [str(self._power_automation_script), "status"],
            15000,
        )
        launch(
            "service",
            [
                "/usr/bin/systemctl", "is-active",
                "iulinux-power-automation.service",
            ],
            2000,
        )

    @Slot(bool, str, str, bool, int, int, str)
    def savePowerAutomation(self, enabled, ac, battery, low_enabled,
                            threshold, hysteresis, low_profile):
        if self._power_automation_busy:
            return
        try:
            original = json.loads(self._power_automation_config.read_text(encoding='utf-8'))
            if not isinstance(original, dict):
                raise ValueError('Power automation configuration is invalid')
            cfg = {
                'version': 1,
                'enabled': enabled,
                'ac_profile': ac,
                'battery_profile': battery,
                'low_battery': {
                    'enabled': low_enabled,
                    'threshold_percent': threshold,
                    'hysteresis_percent': hysteresis,
                    'profile': low_profile,
                },
                'poll_interval_seconds': original['poll_interval_seconds'],
            }
            if ac not in {'balanced', 'power-saver', 'performance'} or battery not in {'balanced', 'power-saver', 'performance'} or low_profile not in {'balanced', 'power-saver', 'performance'}:
                raise ValueError('Invalid profile selection')
            if enabled:
                if not self._power_provider.get("generic_writes"):
                    raise ValueError("Generic power ownership is unavailable")
                used = {ac, battery}
                if low_enabled:
                    used.add(low_profile)
                if used - self._supported_power_profiles:
                    raise ValueError('Selected profile is not supported on this hardware')
            if not 5 <= threshold <= 40 or not 2 <= hysteresis <= 15:
                raise ValueError('Invalid low-battery threshold or hysteresis')
            if not self._power_automation_writer.is_file():
                raise RuntimeError('Power automation configuration helper is not installed')
            payload = json.dumps(cfg, separators=(',', ':'))
            if len(payload.encode('utf-8')) > 4096:
                raise ValueError('Configuration too large')
            self._power_automation_busy = True
            self.powerAutomationChanged.emit()
            self._power_automation_process.start(
                '/usr/bin/pkexec',
                [str(self._power_automation_writer), 'set', payload]
            )
        except Exception as exc:
            self._set_error(str(exc))
            self.powerAutomationOperationFinished.emit(False, str(exc))

    def _onPowerAutomationFinished(self, exit_code, exit_status):
        output = bytes(self._power_automation_process.readAllStandardOutput()).decode('utf-8', errors='replace').strip()
        success = exit_code == 0 and exit_status == QProcess.ExitStatus.NormalExit
        self._power_automation_busy = False
        message = output or ('Settings saved' if success else 'Power configuration not saved')
        self._set_error('' if success else message)
        self.refreshPowerAutomation()
        self.powerAutomationChanged.emit()
        self.powerAutomationOperationFinished.emit(success, message)

    def _onPowerAutomationProcessError(self, _error):
        if self._power_automation_process.state() == QProcess.ProcessState.NotRunning and self._power_automation_busy:
            self._power_automation_busy = False
            self._set_error('Unable to start privileged power configuration helper')
            self.powerAutomationChanged.emit()
            self.powerAutomationOperationFinished.emit(False, self._action_error)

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
        state = self._power_provider
        profile = state.get('current_profile')
        if profile:
            return {'power-saver': 'Saver', 'balanced': 'Balanced', 'performance': 'Performance'}.get(profile, profile)
        return 'Unavailable' if state else self._power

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
        if self._processorPowerSessionControlObject():
            if self._processorEffectiveRanges() is not None:
                return "Session only"
            return "Locked"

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

        if policy.get("status") not in {"experimental", "validated"}:
            return {}

        control = policy.get(
            "session_control"
        )

        if not isinstance(
            control,
            dict,
        ):
            return {}

        if control.get("development_enabled") is not True:
            return {}

        if control.get("persistence") is not False:
            return {}

        return control

    def _processorEffectiveRange(self, role):
        """Match the privileged writer's integer-watt policy intersection."""
        control = self._processorPowerSessionControlObject()
        report = self._processorPowerObject()
        if not control or report.get("capability_detected") is not True:
            return None
        domain = report.get("selected_domain")
        policy_report = self._processorPowerPolicyObject()
        backend = policy_report.get("backend") or {}
        if (not isinstance(domain, dict) or domain.get("enabled") == 0
                or domain.get("semantics") != "intel-rapl"
                or domain.get("backend_id") != "intel-rapl-mmio"
                or domain.get("backend_id") != backend.get("backend_id")
                or domain.get("name") != backend.get("domain_name")):
            return None
        ranges, custom = report.get("control_ranges"), control.get("custom")
        if not isinstance(ranges, dict) or not isinstance(custom, dict):
            return None
        roles = {"pl1_w": "sustained", "pl2_w": "short-term"}
        detected_role = roles.get(role)
        constraints = domain.get("constraints")
        detected = ranges.get(role)
        if (detected_role is None
                or not isinstance(constraints, list)
                or not isinstance(detected, dict)):
            return None
        matches = [
            item for item in constraints
            if isinstance(item, dict)
            and item.get("role") == detected_role
        ]
        if len(matches) != 1:
            return None
        observed = matches[0].get("power_limit_w")
        reported = detected.get("current_w")
        if (type(observed) not in (int, float)
                or type(reported) not in (int, float)
                or not math.isfinite(observed)
                or not math.isfinite(reported)
                or observed <= 0 or reported <= 0
                or observed != reported):
            return None

        def positive_power(value):
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                raise ValueError("Invalid positive power value")
            return value


        def whole_positive(value):
            value = positive_power(value)
            if int(value) != value:
                raise ValueError("Expected positive whole watts")
            return int(value)


        def effective_range(policy, detected):
            if not isinstance(policy, dict) or not isinstance(detected, dict):
                raise ValueError("Missing power range")
            if policy.get("max_source") != "detected-role":
                raise ValueError("Unsupported policy maximum source")
            minimum = positive_power(policy.get("min"))
            hardware_min = detected.get("min_w")
            if hardware_min is not None:
                minimum = max(minimum, positive_power(hardware_min))
            maximum = positive_power(detected.get("max_w"))
            source = detected.get("max_source")
            if source not in {"selected-explicit-max", "peer-role-limit", "current-role-limit"}:
                raise ValueError("Unknown detected maximum source")
            if (source == "peer-role-limit" and "max" not in policy
                    and policy.get("allow_peer_role_limit") is not True):
                raise ValueError("Peer-derived limits require an explicit policy allowance")
            if "max" in policy:
                maximum = min(maximum, positive_power(policy["max"]))
            step = whole_positive(policy.get("step"))
            lower, upper = math.ceil(minimum), math.floor(maximum)
            if upper < lower:
                raise ValueError("Empty power range")
            # The step lattice is anchored at the effective minimum, as in the existing writer.
            upper = lower + ((upper - lower) // step) * step
            return lower, upper, step
        try:
            return effective_range(custom.get(role), ranges.get(role))
        except (ValueError, TypeError, OverflowError):
            return None

    def _processorEffectiveRanges(self):
        pl1 = self._processorEffectiveRange("pl1_w")
        pl2 = self._processorEffectiveRange("pl2_w")
        if pl1 is None or pl2 is None or pl1[0] > pl2[1]:
            return None
        upper = min(pl1[1], pl2[1])
        upper = pl1[0] + ((upper - pl1[0]) // pl1[2]) * pl1[2]
        return (pl1[0], upper, pl1[2]), pl2

    def _processorRangeField(self, role, index):
        ranges = self._processorEffectiveRanges()
        return float(ranges[role][index]) if ranges is not None else -1.0

    @Property(bool, notify=processorPowerChanged)
    def processorPowerSessionControlAvailable(self):
        return self._processorEffectiveRanges() is not None

    @Property(bool, notify=processorPowerChanged)
    def processorPowerRecommendedAvailable(self):
        return self.processorPowerPairValid(self.processorPowerRecommendedPl1,
                                            self.processorPowerRecommendedPl2)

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
        return self._processorRangeField(0, 0)

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl1Max(self):
        return self._processorRangeField(0, 1)

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl1Step(self):
        return self._processorRangeField(0, 2)

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl2Min(self):
        return self._processorRangeField(1, 0)

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl2Max(self):
        return self._processorRangeField(1, 1)

    @Property(float, notify=processorPowerChanged)
    def processorPowerCustomPl2Step(self):
        return self._processorRangeField(1, 2)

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

    @Property(bool, notify=firmwareBusyChanged)
    def firmwareBusy(self):
        return self._firmware_busy

    def _setFirmwareBusy(self, value):
        if self._firmware_busy != value:
            self._firmware_busy = value
            self.firmwareBusyChanged.emit()

    @Slot()
    def refreshFirmware(self):
        self._startFirmwareProbe(False)

    @Slot()
    def refreshFirmwareMetadata(self):
        self._startFirmwareProbe(True)

    def _startFirmwareProbe(self, refresh_metadata):
        process = self._firmware_process
        if self._firmware_busy or process.state() != QProcess.ProcessState.NotRunning:
            return
        self._setFirmwareBusy(True)
        self._firmware_report_at = 0.0
        self._firmware_watchdog.start(105000 if refresh_metadata else 55000)
        process.start(str(self._firmware_status_helper),
                      ["--refresh-metadata"] if refresh_metadata else [])

    def _on_firmware_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._firmware_watchdog.stop()
            self._publish_firmware_result(None, "Unable to start firmware helper")
            self._setFirmwareBusy(False)

    def _on_firmware_finished(self, exit_code, exit_status):
        self._firmware_watchdog.stop()
        output = None
        if exit_code == 0 and exit_status == QProcess.ExitStatus.NormalExit:
            output = bytes(self._firmware_process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._publish_firmware_result(output, "Firmware query failed or timed out")
        self._setFirmwareBusy(False)

    def _publish_firmware_result(self, output, error=""):
        report = {'schema_version': 1, 'available': False, 'provider': 'fwupd',
                  'updates': [], 'update_count': 0, 'reviewable_count': 0,
                  'metadata_state': 'unavailable', 'query_error': error, 'refresh_result': '',
                  'service_version': '', 'device_count': 0, 'supported_device_count': 0,
                  'lvfs_enabled': False, 'lvfs_testing_enabled': False, 'metadata_fresh': None,
                  'enabled_remote_count': 0, 'metadata_age_seconds': None,
                  'refresh_interval_seconds': None, 'remotes_trailing_output': False}
        if output is not None:
            try:
                parsed = json.loads(output)
                if isinstance(parsed, dict) and parsed.get('schema_version') == 1 and isinstance(parsed.get('updates'), list):
                    report = parsed
            except (ValueError, TypeError):
                pass
        self._firmware_report_at = time.monotonic() if report.get('available') is True else 0.0
        serialized = json.dumps(report, sort_keys=True, separators=(",", ":"))
        if serialized != self._firmware_json:
            self._firmware_json = serialized
            self.firmwareChanged.emit()

    @Slot(str)
    def reviewFirmwareUpdate(self, component_id):
        component_id = str(component_id).strip()
        if (self._firmware_busy or not self._firmware_report_at
                or time.monotonic() - self._firmware_report_at > 300):
            self._set_error("Refresh firmware status before reviewing an update")
            return
        if (not component_id or len(component_id) > 180
                or not all(c.isascii() and (c.isalnum() or c in "._+-") for c in component_id)):
            self._set_error("Invalid firmware identifier")
            return
        report = json.loads(self._firmware_json)
        if (report.get('available') is not True or report.get('metadata_fresh') is not True
                or report.get('lvfs_enabled') is not True
                or not any(isinstance(item, dict) and item.get('component_id') == component_id
                           and item.get('reviewable') is True for item in report.get('updates', []))):
            self._set_error("Firmware candidate is not eligible for review; refresh status and inspect device problems")
            return
        # Discover/fwupd independently recheck the candidate and own approval,
        # authorization, installation and reboot. No firmware writes here.
        self._openDiscover(["--application", "appstream://" + component_id])

    # This announcement is shipped with the desktop package. Update its ID only
    # when publishing new feature content, not on every maintenance revision.
    _FEATURE_ANNOUNCEMENT = "alpha1-46-dock-recovery"
    _FEATURE_TEXT = ("Explore the compact IULinux Dock with optional, reversible layout repair. "
                     "Existing panels are not reset by updates. This release also brings the integrated App Store, "
                     "configuration recovery, system health diagnostics, optional security updates, firmware metadata "
                     "review and hardware-aware power and display settings.")

    @Property(str, notify=dockMigrationChanged)
    def dockMigrationJson(self):
        return self._dock_migration_json

    @Property(bool, notify=dockMigrationChanged)
    def dockMigrationBusy(self):
        return self._dock_migration_process is not None

    @Slot()
    def refreshDockMigration(self):
        self._startDockMigration('status', '')

    @Slot(str, str)
    def changeDockMigration(self, action, token):
        if action not in ('apply', 'restore') or len(token) != 64:
            return
        self._startDockMigration(action, token)

    def _startDockMigration(self, action, token):
        if self._dock_migration_process is not None:
            return
        process = QProcess(self)
        self._dock_migration_process = process
        self.dockMigrationChanged.emit()
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)
        timed_out = False

        def finish(code, normal):
            if self._dock_migration_process is not process:
                return
            watchdog.stop()
            try:
                if timed_out or not normal:
                    raise ValueError('Dock operation outcome not established; check the dock before retrying.')
                result = json.loads(bytes(process.readAllStandardOutput()).decode('utf-8'))
                if not isinstance(result, dict):
                    raise ValueError('Invalid dock response')
                success = code == 0 and result.get('ok') is True
            except (ValueError, UnicodeError) as exc:
                result = {'message': str(exc), 'ok': False}
                success = False
            self._dock_migration_json = json.dumps(result)
            self._dock_migration_process = None
            process.deleteLater()
            self.dockMigrationChanged.emit()
            self.dockMigrationFinished.emit(action, success)

        def timeout():
            nonlocal timed_out
            timed_out = True
            process.kill()

        process.finished.connect(lambda code, status: finish(code, status == QProcess.ExitStatus.NormalExit))
        process.errorOccurred.connect(lambda error: finish(-1, False)
                                      if error == QProcess.ProcessError.FailedToStart else None)
        watchdog.timeout.connect(timeout)
        args = ['-B', '/usr/lib/iulinux/settings/dock_migration.py', action]
        if token:
            args.append(token)
        process.start('/usr/bin/python3', args)
        watchdog.start(45000)


    def _featureSettings(self):
        settings = QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                             "IULinux", "FeatureNotifications")
        settings.setFallbacksEnabled(False)
        return settings

    @Property(str, constant=True)
    def featureAnnouncement(self):
        return self._FEATURE_TEXT

    @Property(bool, notify=featureNotificationsChanged)
    def featureNotificationsEnabled(self):
        if os.geteuid() == 0:
            return False
        settings = self._featureSettings()
        settings.sync()
        return (settings.status() == QSettings.Status.NoError
                and settings.value("enabled", False) in (True, "true"))

    @Slot(bool)
    def setFeatureNotificationsEnabled(self, enabled):
        if os.geteuid() == 0:
            return
        settings = self._featureSettings()
        settings.setValue("enabled", bool(enabled))
        settings.sync()
        if settings.status() != QSettings.Status.NoError:
            self._set_error("Could not save feature notification preference")
        self.featureNotificationsChanged.emit()
        if enabled:
            self.notifyNewFeatures()

    @Slot()
    def notifyNewFeatures(self):
        # No package downloads, polling, service activation or privileged work.
        # The in-app announcement remains available without notify-send.
        if not self.featureNotificationsEnabled:
            return
        settings = self._featureSettings()
        settings.sync()
        key = "announced/" + self._FEATURE_ANNOUNCEMENT
        if (settings.status() != QSettings.Status.NoError
                or settings.value(key, False) in (True, "true")):
            return
        if not os.access("/usr/bin/notify-send", os.X_OK):
            return
        # Reserve the announcement before starting the notifier. Avoid repeated
        # launches when settings cannot be saved. Launch success is not proof
        # that Plasma displayed a notification.
        settings.setValue(key, True)
        settings.sync()
        if settings.status() != QSettings.Status.NoError:
            return
        started, _pid = QProcess.startDetached(
            "/usr/bin/notify-send", ["--app-name=IULinux", "--icon=iulinux",
                                    "What's new in IULinux", self._FEATURE_TEXT])
        if not started:
            settings.remove(key)
            settings.sync()

    @Property(str, notify=updatePolicyChanged)
    def updatePolicyJson(self):
        return self._update_policy_json

    @Property(bool, notify=updatePolicyChanged)
    def updatePolicyBusy(self):
        return self._update_policy_busy

    @Property(str, notify=updatePolicyChanged)
    def updatePolicyMessage(self):
        return self._update_policy_message

    @Slot()
    def refreshUpdatePolicy(self):
        self._runUpdatePolicy(None)

    @Slot(str)
    def saveUpdatePolicy(self, mode):
        if mode not in ("manual", "security"):
            self._set_error("Invalid update policy")
            return
        self._runUpdatePolicy(mode)

    def _runUpdatePolicy(self, mode):
        if self._update_policy_busy:
            return
        helper = "/usr/lib/iulinux/iulinux-update-policy"
        process = QProcess(self)
        self._update_policy_process = process
        self._update_policy_busy = True
        if mode is not None:
            self._update_policy_message = ""
        self.updatePolicyChanged.emit()
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)

        def finish(success, stdout, stderr):
            if self._update_policy_process is not process:
                return
            watchdog.stop()
            self._update_policy_process = None
            self._update_policy_busy = False
            if mode is None:
                try:
                    result = json.loads(stdout) if success else None
                    if not isinstance(result, dict):
                        raise ValueError("Unable to inspect update policy")
                except (ValueError, TypeError):
                    result = {"available": False, "error": stderr or "Update policy status failed"}
                self._update_policy_json = json.dumps(result)
            else:
                self._update_policy_message = stdout.strip() if success else (stderr.strip() or "Policy change failed or authorization was cancelled")
                self._update_policy_json = "{}"
            process.deleteLater()
            self.updatePolicyChanged.emit()
            if mode is not None:
                self.refreshUpdatePolicy()

        def completed(code, status):
            finish(code == 0 and status == QProcess.ExitStatus.NormalExit,
                   bytes(process.readAllStandardOutput()).decode("utf-8", errors="replace"),
                   bytes(process.readAllStandardError()).decode("utf-8", errors="replace"))

        def failed(error):
            if error == QProcess.ProcessError.FailedToStart:
                finish(False, "", process.errorString())

        process.finished.connect(completed)
        process.errorOccurred.connect(failed)
        if mode is None:
            watchdog.timeout.connect(process.kill)
            watchdog.start(35000)
            process.start(helper, ["status"])
        else:
            # Never kill an authenticated writer mid atomic replacement or rollback.
            process.start("/usr/bin/pkexec", [helper, "set", mode])

    @Slot()
    def refreshApps(self):
        self.refreshUpdatePolicy()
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
        report = {'schema_version': 1, 'catalog_available': False, 'catalog_components': 0, 'featured_count': 0, 'featured': [], 'updates': {'available': False, 'error': 'Software status unavailable', 'count': 0, 'iulinux_count': 0, 'packages': []}, 'reboot_required': None, 'discover_available': False, 'packagekit_expected': False, 'firmware_tool_available': False, 'catalog_provider': 'AppStream', 'transaction_provider': 'PackageKit', 'package_provider': 'APT', 'authorization_provider': 'Polkit'}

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

    @Property(str, notify=kernelStatusChanged)
    def kernelStatusJson(self):
        return self._kernel_status_json

    @Property(bool, notify=kernelStatusChanged)
    def kernelStatusBusy(self):
        return self._kernel_status_process is not None

    @Slot()
    def refreshKernelStatus(self):
        if self._kernel_status_process is not None:
            return
        process = QProcess(self)
        self._kernel_status_process = process
        self._kernel_status_json = '{}'
        self.kernelStatusChanged.emit()
        timer = QTimer(process)
        timer.setSingleShot(True)

        def finish(ok):
            if self._kernel_status_process is not process:
                return
            timer.stop()
            try:
                data = json.loads(bytes(process.readAllStandardOutput())) if ok else None
                if not isinstance(data, dict) or data.get('schema') != 1:
                    raise ValueError('Invalid kernel status')
            except (ValueError, TypeError):
                data = {'error': 'Kernel status unavailable or timed out'}
            self._kernel_status_json = json.dumps(data)
            self._kernel_status_process = None
            process.deleteLater()
            self.kernelStatusChanged.emit()

        process.finished.connect(lambda code, status: finish(code == 0 and status == QProcess.ExitStatus.NormalExit))
        process.errorOccurred.connect(lambda error: finish(False) if error == QProcess.ProcessError.FailedToStart else None)
        timer.timeout.connect(process.kill)
        timer.start(22000)
        process.start('/usr/lib/iulinux/iulinux-kernel-status', [])

    @Slot(str)
    def openBootInspection(self, operation):
        actions = {'integrity': ['/usr/lib/iulinux/iulinux-boot-integrity', '--json'],
                   'recovery': ['/usr/lib/iulinux/iulinux-boot-recovery', 'status']}
        if operation not in actions:
            self._set_error('Invalid boot inspection operation')
            return
        command = ['/usr/bin/xdg-terminal-exec', '/usr/bin/bash', '-c',
                   '/usr/bin/sudo "$@"; rc=$?; '
                   'printf "\\nInspection exit status: %s (not proof of bootability)\\n" "$rc"; '
                   'printf "Press Enter to close this window. "; IFS= read -r _; exit "$rc"',
                   'iulinux-boot-inspection', *actions[operation]]
        try:
            subprocess.Popen(command, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._set_error('')
        except OSError as exc:
            self._set_error('Unable to open boot inspection: ' + str(exc))

    @Slot(str)
    def openGuardedSystemUpdate(self, operation):
        if operation not in ("check", "upgrade"):
            self._set_error("Invalid system update operation")
            return
        # Fixed command and arguments; no shell interpolation of user input.
        # Existing sudo authorization, APT confirmation and Guardian stay intact.
        command = ["/usr/bin/xdg-terminal-exec", "/usr/bin/bash", "-c",
                   '/usr/bin/sudo /usr/bin/iulinux-update "$1"; rc=$?; '
                   'printf "\\nIULinux updater exit status: %s\\n" "$rc"; '
                   'printf "Press Enter to close this window. "; '
                   'IFS= read -r _; exit "$rc"',
                   "iulinux-update", operation]
        try:
            subprocess.Popen(command, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._set_error("")
        except OSError as exc:
            self._set_error("Unable to open system updater: " + str(exc))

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

        self._refreshReport(
            "storage-details", self._storage_status_helper, 5000, report,
            "_storage_details_json", self.storageDetailsChanged,
        )

    # The native modules remain the owners of their respective settings.
    # Do not execute arbitrary module names supplied by the QML frontend.
    _KDE_MODULES = frozenset({
        "kcm_block_devices", "kcm_device_automounter",
        "kcm_keyboard", "kcm_keys", "kcm_mouse", "kcm_touchpad",
        "kcm_touchscreen", "kcm_tablet",
        "kcm_lookandfeel", "kcm_colors", "kcm_icons", "kcm_fonts",
        "kcm_wallpaper", "kcm_kwin_effects", "kcm_kwindecoration",
        "kcm_pulseaudio", "kcm_networkmanagement", "kcm_bluetooth",
        "kcm_kscreen", "kcm_screenlocker", "kcm_powerdevilprofilesconfig",
    })

    @Property(str, notify=kdeNavigationErrorChanged)
    def kdeNavigationError(self):
        return self._kde_navigation_error

    def _setKdeNavigationError(self, message):
        if message != self._kde_navigation_error:
            self._kde_navigation_error = message
            self.kdeNavigationErrorChanged.emit()

    @Slot()
    def clearKdeNavigationError(self):
        self._setKdeNavigationError("")

    @Slot()
    def openKdeSystemSettings(self):
        self._launchKdeConfiguration("systemsettings", ["/usr/bin/systemsettings"])

    def _openKdeConfiguration(self, module):
        if not isinstance(module, str) or module not in self._KDE_MODULES:
            self._setKdeNavigationError("Unsupported KDE settings module")
            return
        self._launchKdeConfiguration(module, ["/usr/bin/kcmshell6", module])

    def _launchKdeConfiguration(self, key, argv):
        existing = self._kde_processes.get(key)
        if existing is not None and existing.poll() is None:
            # Don't create a second independent editor for the same module.
            self._setKdeNavigationError("This KDE settings window is already open.")
            return
        try:
            process = subprocess.Popen(
                argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=True,
            )
        except OSError as exc:
            self._setKdeNavigationError(f"Unable to open {key}: {exc}")
            return
        self._kde_processes[key] = process
        self._setKdeNavigationError("")
        self._kde_process_timer.start()

    def _pollKdeConfiguration(self):
        closed = False
        for key, process in list(self._kde_processes.items()):
            result = process.poll()
            if result is None:
                continue
            del self._kde_processes[key]
            closed = True
            if result != 0:
                self._setKdeNavigationError(
                    f"KDE settings ({key}) exited with status {result}. "
                    "The requested module may be unavailable."
                )
        if not self._kde_processes:
            self._kde_process_timer.stop()
        if closed:
            self.refreshNativeSettings()

    @Slot()
    def refreshNativeSettings(self):
        # Refresh only native settings on the visible page. Avoid resetting
        # user drafts, triggering hardware writes or launching other windows.
        callbacks = {
            2: (self.refreshDisplay,),
            3: (self.refreshPowerProfiles, self.refreshPowerAutomation),
            4: (self.refreshConnectivity,),
            5: (self.refreshAudio,),
            6: (self.refreshAppearance,),
            7: (self.refreshInput,),
            8: (self.refreshStorageDetails,),
        }
        self._queuePageRefresh(callbacks.get(self._active_page, ()))

    def _openStorageKcm(
        self,
        module,
    ):
        self._openKdeConfiguration(module)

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

    def _processorPresetStorageKey(self):
        """Bind saved values to this installation and validated hardware policy.

        Presets are user preferences, not privileged or boot-time policy.
        """
        if not self.processorPowerSessionControlAvailable:
            return None
        report = self._processorPowerPolicyObject()
        policy_id = report.get("policy_id")
        if not isinstance(policy_id, str) or not policy_id.strip():
            return None
        try:
            machine_id = Path("/etc/machine-id").read_text(encoding="ascii").strip()
        except (OSError, UnicodeError):
            return None
        if not machine_id:
            return None
        identity = [machine_id, policy_id, platform.machine()]
        for name in ("sys_vendor", "product_name", "board_name", "bios_version"):
            try:
                identity.append(Path("/sys/class/dmi/id", name).read_text(
                    encoding="utf-8").strip())
            except (OSError, UnicodeError):
                identity.append("")
        digest = hashlib.sha256(json.dumps(identity).encode("utf-8")).hexdigest()
        return "processorPresets/v1/" + digest

    def _processorPresetSettings(self):
        settings = QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                             "IULinux", "ProcessorPowerPresets")
        settings.setFallbacksEnabled(False)
        return settings

    def _validatedProcessorPreset(self, pl1, pl2):
        if not self.processorPowerSessionControlAvailable:
            raise ValueError("Processor power controls are not available for this policy")
        if type(pl1) not in (int, float) or type(pl2) not in (int, float):
            raise ValueError("Invalid processor power values")
        if not math.isfinite(pl1) or not math.isfinite(pl2):
            raise ValueError("Invalid processor power values")
        # Reject silent rounding: the current privileged interface uses integer watts.
        if int(pl1) != pl1 or int(pl2) != pl2:
            raise ValueError("Processor power values must be whole watts")
        pl1, pl2 = int(pl1), int(pl2)
        limits = (self.processorPowerCustomPl1Min, self.processorPowerCustomPl1Max,
                  self.processorPowerCustomPl2Min, self.processorPowerCustomPl2Max)
        if not all(math.isfinite(v) and v > 0 for v in limits):
            raise ValueError("Validated power limits are unavailable")
        if not (limits[0] <= pl1 <= limits[1] and limits[2] <= pl2 <= limits[3]
                and pl1 <= pl2):
            raise ValueError("Preset exceeds the currently available power range")
        ranges = self._processorEffectiveRanges()
        if ranges is None or any((value - spec[0]) % spec[2]
                                 for value, spec in zip((pl1, pl2), ranges)):
            raise ValueError("Processor power values must follow the validated wattage steps")
        return {"pl1_w": pl1, "pl2_w": pl2}

    @Slot(float, float, result=bool)
    def processorPowerPairValid(self, pl1, pl2):
        try:
            self._validatedProcessorPreset(pl1, pl2)
            return True
        except (ValueError, TypeError, OverflowError):
            return False

    def _refreshProcessorLimitsForAction(self):
        self.refreshProcessorPower()
        self.refreshProcessorPowerPolicy()

    @Slot(int, result=str)
    def loadProcessorPreset(self, slot):
        self._refreshProcessorLimitsForAction()
        if not 0 <= slot < 3:
            return "null"
        preset = json.loads(self.processorPresetsJson)[slot]
        if preset is None or not preset["available"]:
            return "null"
        return json.dumps({"pl1_w": preset["pl1_w"], "pl2_w": preset["pl2_w"]})

    @Property(bool, notify=processorPowerChanged)
    def processorPresetStorageAvailable(self):
        return self._processorPresetStorageKey() is not None

    @Property(str, notify=processorPowerChanged)
    def processorPresetsJson(self):
        presets = [None, None, None]
        key = self._processorPresetStorageKey()
        if key is None:
            return json.dumps(presets)
        settings = self._processorPresetSettings()
        for slot in range(3):
            try:
                raw = settings.value(f"{key}/slot{slot}", "", type=str)
                if not raw or len(raw) > 256:
                    continue
                value = json.loads(raw)
                if not isinstance(value, dict) or set(value) != {"pl1_w", "pl2_w"}:
                    continue
                pl1, pl2 = value["pl1_w"], value["pl2_w"]
                # Stored preferences are not authorization to write hardware.
                # Retain valid historical values even if the current policy rejects them.
                if any(type(v) not in (int, float) or not math.isfinite(v)
                       or int(v) != v or v <= 0 for v in (pl1, pl2)) or pl1 > pl2:
                    continue
                presets[slot] = {"pl1_w": int(pl1), "pl2_w": int(pl2),
                                 "available": self.processorPowerPairValid(pl1, pl2)}
            except (ValueError, TypeError, OverflowError):
                continue
        return json.dumps(presets)

    @Slot(int, float, float, result=bool)
    def saveProcessorPreset(self, slot, pl1, pl2):
        self._refreshProcessorLimitsForAction()
        try:
            key = self._processorPresetStorageKey()
            if key is None or not 0 <= slot < 3:
                raise ValueError("Processor preset storage is unavailable")
            value = self._validatedProcessorPreset(pl1, pl2)
            settings = self._processorPresetSettings()
            settings.setValue(f"{key}/slot{slot}", json.dumps(value))
            settings.sync()
            if settings.status() != QSettings.Status.NoError:
                raise RuntimeError("Unable to save processor preset")
        except (ValueError, RuntimeError, OverflowError) as exc:
            self._set_error(str(exc))
            return False
        self._set_error("")
        self.processorPowerChanged.emit()
        return True

    @Slot(int, result=bool)
    def deleteProcessorPreset(self, slot):
        try:
            key = self._processorPresetStorageKey()
            if key is None or not 0 <= slot < 3:
                raise ValueError("Processor preset storage is unavailable")
            settings = self._processorPresetSettings()
            settings.remove(f"{key}/slot{slot}")
            settings.sync()
            if settings.status() != QSettings.Status.NoError:
                raise RuntimeError("Unable to delete processor preset")
        except (ValueError, RuntimeError) as exc:
            self._set_error(str(exc))
            return False
        self._set_error("")
        self.processorPowerChanged.emit()
        return True

    @Property(bool, notify=processorPowerChanged)
    def processorStartupAvailable(self):
        return (self.processorPowerSessionControlAvailable and
                self._processorPowerSessionControlObject().get("startup_restore_opt_in") is True)

    @Slot(result=str)
    def processorStartupServiceState(self):
        try:
            result = subprocess.run(["/usr/bin/systemctl", "is-enabled", "iulinux-processor-power-startup.service"],
                                    capture_output=True, text=True, timeout=3, check=False)
            state = result.stdout.strip()
            if result.returncode == 0 and state == "enabled":
                return "Startup service enabled (saved limits revalidated on boot)."
            if state == "disabled":
                return "Startup service disabled."
            return "Startup service state: " + (state or "unavailable")
        except Exception:
            return "Startup service state unavailable."

    def _runProcessorStartup(self, arguments):
        try:
            result = subprocess.run(["/usr/bin/pkexec", "/usr/lib/iulinux/iulinux-processor-power-startup", *arguments],
                                    capture_output=True, text=True, timeout=120, check=False)
            if result.returncode != 0:
                self._set_error(result.stderr.strip() or "Startup restoration change failed or was cancelled.")
                return False
            self._set_error("")
            return True
        except Exception as exc:
            self._set_error(str(exc))
            return False

    @Slot(float, float, result=bool)
    def rememberProcessorStartup(self, pl1, pl2):
        self._refreshProcessorLimitsForAction()
        if not self.processorStartupAvailable:
            self._set_error("Startup restoration is unavailable for this hardware policy")
            return False
        try:
            pair = self._validatedProcessorPreset(pl1, pl2)
        except (ValueError, TypeError, OverflowError) as exc:
            self._set_error(str(exc))
            return False
        return self._runProcessorStartup(["enable", str(pair["pl1_w"]), str(pair["pl2_w"])])

    @Slot(result=bool)
    def disableProcessorStartup(self):
        return self._runProcessorStartup(["disable"])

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
    def setProcessorPowerLimits(self, pl1_w, pl2_w):
        self._refreshProcessorLimitsForAction()
        try:
            pair = self._validatedProcessorPreset(pl1_w, pl2_w)
        except (ValueError, TypeError, OverflowError) as exc:
            self._set_error(str(exc))
            return
        self._runProcessorPowerControl(["apply-custom", str(pair["pl1_w"]), str(pair["pl2_w"])])

    @Slot()
    def restoreRecommendedProcessorPower(self):
        self._refreshProcessorLimitsForAction()
        if not self.processorPowerRecommendedAvailable:
            self._set_error("Recommended limits are outside the current validated range")
            return
        self._runProcessorPowerControl(["apply-recommended"])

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

        self._refreshReport(
            "input", self._input_status_helper, 4000, report,
            "_input_json", self.inputChanged,
        )

    def _openInputKcm(
        self,
        module,
    ):
        self._openKdeConfiguration(module)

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

        self._refreshReport(
            "appearance", self._appearance_status_helper, 4000, report,
            "_appearance_json", self.appearanceChanged,
        )

    def _openAppearanceKcm(
        self,
        module,
    ):
        self._openKdeConfiguration(module)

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

        self._refreshReport(
            "audio", self._audio_status_helper, 4000, report,
            "_audio_json", self.audioChanged,
        )

    @Slot()
    def openAudioConfiguration(self):
        self._openKdeConfiguration("kcm_pulseaudio")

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

        self._refreshReport(
            "connectivity", self._connectivity_status_helper, 4000, report,
            "_connectivity_json", self.connectivityChanged,
        )

    @Slot()
    def openNetworkConfiguration(self):
        self._openKdeConfiguration("kcm_networkmanagement")

    @Slot()
    def openBluetoothConfiguration(self):
        self._openKdeConfiguration("kcm_bluetooth")

    @Slot()
    def refreshDisplay(self):
        # Do not block the confirmation UI with a KScreen probe mid-trial.
        if self._display_trial is not None:
            return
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

        for output in report.get('outputs', []):
            if output.get('refresh_editable'):
                output['refresh_presets'] = self._displayPresets(output)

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
        if getattr(self, '_display_trial', None) is not None:
            self._set_error('Finish the refresh-rate trial first.')
            return
        self._openKdeConfiguration("kcm_kscreen")

    def _displayPresetSettings(self):
        settings = QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                             "IULinux", "DisplayRefreshPresets")
        settings.setFallbacksEnabled(False)
        return settings

    def _displayPresetKey(self, output, slot):
        identity = output.get('identity', '')
        if slot not in (0, 1, 2) or len(identity) != 64:
            raise ValueError('Invalid display preset identity')
        digest = hashlib.sha256((output['connector'] + ':' + identity).encode()).hexdigest()
        return f'refresh/v1/{digest}/{slot}'

    @staticmethod
    def _displayModeTiming(mode):
        return {key: mode[key] for key in ('width', 'height', 'refresh_hz')}

    def _displayPresets(self, output):
        settings = self._displayPresetSettings()
        presets = []
        for slot in range(3):
            try:
                saved = json.loads(settings.value(self._displayPresetKey(output, slot), 'null'))
                matches = [m for m in output.get('refresh_modes', [])
                           if self._displayModeTiming(m) == saved]
                presets.append({'saved': saved, 'mode': matches[0] if len(matches) == 1 else None})
            except (ValueError, TypeError, KeyError):
                presets.append({'saved': None, 'mode': None})
        return presets

    def _findEditableDisplay(self, connector, identity):
        self.refreshDisplay()
        outputs = json.loads(self._display_json).get('outputs', [])
        matches = [o for o in outputs if o.get('connector') == connector
                   and o.get('identity') == identity and o.get('refresh_editable')]
        if len(matches) != 1:
            raise ValueError('Display is no longer available for refresh-rate changes.')
        return matches[0]

    @Slot(str, str, str, int)
    def saveDisplayPreset(self, connector, identity, target_json, slot):
        if self._display_trial is not None:
            return
        try:
            output = self._findEditableDisplay(connector, identity)
            mode = json.loads(target_json)
            if mode not in output['refresh_modes']:
                raise ValueError('Selected refresh rate is no longer available.')
            timing = self._displayModeTiming(mode)
            if sum(self._displayModeTiming(m) == timing for m in output['refresh_modes']) != 1:
                raise ValueError('This timing is ambiguous; use KDE Display Configuration.')
            settings = self._displayPresetSettings()
            settings.setValue(self._displayPresetKey(output, slot), json.dumps(timing))
            settings.sync()
            if settings.status() != QSettings.Status.NoError:
                raise ValueError('Unable to save display preset.')
            self._set_error('')
            self.refreshDisplay()
        except (ValueError, OSError, KeyError) as exc:
            self._set_error(str(exc))

    @Slot(str, str, int)
    def clearDisplayPreset(self, connector, identity, slot):
        if self._display_trial is not None:
            return
        try:
            output = self._findEditableDisplay(connector, identity)
            settings = self._displayPresetSettings()
            settings.remove(self._displayPresetKey(output, slot))
            settings.sync()
            if settings.status() != QSettings.Status.NoError:
                raise ValueError('Unable to clear display preset.')
            self._set_error('')
            self.refreshDisplay()
        except (ValueError, OSError, KeyError) as exc:
            self._set_error(str(exc))

    @Slot(str, str, str, str)
    def changeDisplayPowerProfile(self, connector, identity, action, current_json):
        if self._display_trial is not None:
            self._set_error('Finish the refresh-rate trial first.')
            return
        try:
            request = dict(connector=connector, identity=identity, action=action,
                           current=json.loads(current_json))
            result = subprocess.run([str(self._display_status_helper), 'power-profile', json.dumps(request)],
                                    capture_output=True, text=True, timeout=8, check=False)
            payload = json.loads(result.stdout)
            if result.returncode != 0:
                raise ValueError(payload.get('message', 'Unable to configure display power profile.'))
            self._set_error('')
            self.refreshDisplay()
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self._set_error(str(exc))

    @Property(str, notify=displayTrialChanged)
    def displayTrialState(self):
        return self._display_trial_state

    @Property(str, notify=displayTrialChanged)
    def displayTrialMessage(self):
        return self._display_trial_message

    @Property(int, notify=displayTrialChanged)
    def displayTrialSeconds(self):
        return max(0, math.ceil(self._display_trial_deadline - time.monotonic()))

    @Slot(str, str, str, str)
    def tryDisplayRefresh(self, connector, identity, current_id, target_json):
        if self._display_trial is not None:
            return
        log = None
        try:
            if os.geteuid() == 0:
                raise ValueError('Refresh-rate changes must run as the desktop user.')
            for key in ('kcm_kscreen', 'systemsettings'):
                process = self._kde_processes.get(key)
                if process is not None and process.poll() is None:
                    raise ValueError('Close KDE System Settings before changing refresh rate.')
            output = self._findEditableDisplay(connector, identity)
            target = json.loads(target_json)
            if (output['current_mode']['id'] != current_id or target not in output['refresh_modes']
                    or target == output['current_mode']):
                raise ValueError('Display mode changed or is already active.')
            request = dict(connector=connector, identity=identity,
                           current=output['current_mode'], target=target)
            log = tempfile.TemporaryFile()
            self._display_trial = subprocess.Popen(
                [str(self._display_status_helper), 'trial', json.dumps(request)],
                stdin=subprocess.PIPE, stdout=log, stderr=subprocess.DEVNULL,
                start_new_session=True)
            self._display_trial_log = log
            self._display_trial_offset = 0
            self._display_trial_buffer = b''
            self._display_trial_state = 'applying'
            self._display_trial_message = 'Applying refresh-rate trial…'
            self._display_trial_deadline = 0.0
            self._set_error('')
            self.displayTrialChanged.emit()
            self._display_trial_timer.start()
        except (ValueError, OSError, KeyError) as exc:
            if log is not None:
                log.close()
            self._set_error(str(exc))

    @Slot(bool)
    def confirmDisplayRefresh(self, keep):
        if self._display_trial is None or self._display_trial_state != 'confirm':
            return
        try:
            self._display_trial.stdin.write(b'keep\n' if keep else b'revert\n')
            self._display_trial.stdin.flush()
        except OSError:
            pass
        self._display_trial_state = 'applying'
        self._display_trial_message = 'Verifying display mode…'
        self.displayTrialChanged.emit()

    def _pollDisplayTrial(self):
        process = self._display_trial
        if process is None:
            return
        finished = process.poll() is not None
        data = os.pread(self._display_trial_log.fileno(), 65536, self._display_trial_offset)
        self._display_trial_offset += len(data)
        self._display_trial_buffer += data
        while b'\n' in self._display_trial_buffer:
            line, self._display_trial_buffer = self._display_trial_buffer.split(b'\n', 1)
            try:
                event = json.loads(line)
            except ValueError:
                continue
            state = event.get('state')
            if state == 'confirm':
                self._display_trial_state = 'confirm'
                self._display_trial_deadline = time.monotonic() + int(event['seconds'])
                self._display_trial_message = 'Keep this refresh rate? It will revert automatically if not confirmed.'
            elif state in ('done', 'reverted', 'error'):
                self._display_trial_state = state
                self._display_trial_message = event.get('message', '')
        if finished:
            if self._display_trial_state not in ('done', 'reverted', 'error'):
                self._display_trial_state = 'error'
                self._display_trial_message = 'Display trial ended without verification. Use KDE Display Configuration.'
            try:
                process.stdin.close()
            except OSError:
                pass
            self._display_trial_log.close()
            self._display_trial = None
            self._display_trial_timer.stop()
            self.refreshDisplay()
        self.displayTrialChanged.emit()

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

    def _gpuLaunchApplications(self):
        try:
            result = subprocess.run(
                [str(self._gpu_launch_helper), "apps", "--json"],
                capture_output=True,
                text=True,
                timeout=8.0,
                check=False,
            )
            if result.returncode != 0:
                return []

            data = json.loads(result.stdout)
            if data.get("schema_version") != 1:
                return []

            apps = data.get("apps", [])
            if not isinstance(apps, list):
                return []

            return [
                {
                    "id": item["id"],
                    "label": item["label"],
                }
                for item in apps
                if isinstance(item, dict)
                and isinstance(item.get("id"), str)
                and isinstance(item.get("label"), str)
            ]
        except (OSError, ValueError, TypeError,
                subprocess.TimeoutExpired):
            return []

    @Property(str, notify=gpuLaunchChanged)
    def gpuLaunchJson(self):
        return self._gpu_launch_json

    @Property(str, notify=gpuLaunchChanged)
    def gpuLaunchMessage(self):
        return self._gpu_launch_message

    @Slot()
    def refreshGpuLauncher(self):
        report = {
            "status": "unavailable",
            "devices": [],
            "apps": self._gpuLaunchApplications(),
            "message": "GPU selection is unavailable.",
        }
        try:
            if not self._gpu_launch_helper.is_file():
                raise RuntimeError("GPU launcher is not installed.")

            result = subprocess.run(
                [str(self._gpu_launch_helper), "list", "--json"],
                capture_output=True,
                text=True,
                timeout=5.0,
                check=False,
            )
            if result.returncode:
                raise RuntimeError(
                    result.stderr.strip() or "GPU discovery failed."
                )

            data = json.loads(result.stdout)
            if (
                not isinstance(data, dict)
                or data.get("schema_version") != 1
                or data.get("provider") != "switcheroo-control"
                or not isinstance(data.get("devices"), list)
            ):
                raise ValueError("Unrecognized GPU launcher response.")

            devices = []
            for item in data["devices"]:
                if not isinstance(item, dict):
                    continue
                index = item.get("index")
                if type(index) is not int or index < 0:
                    continue
                if any(existing["index"] == index for existing in devices):
                    continue
                devices.append({
                    "index": index,
                    "name": str(item.get("name") or "Unknown GPU")[:160],
                    "default": item.get("default") is True,
                })

            report["devices"] = devices
            report["status"] = "ok" if devices else "unavailable"
            report["message"] = (
                "Select a GPU and application to launch."
                if len(devices) > 1
                else "Only one graphics GPU is currently available."
                if devices else "No selectable GPUs were reported."
            )
        except (OSError, ValueError, RuntimeError,
                subprocess.TimeoutExpired) as exc:
            report["message"] = str(exc)[:300]

        encoded = json.dumps(report, sort_keys=True)
        if encoded != self._gpu_launch_json:
            self._gpu_launch_json = encoded
            self.gpuLaunchChanged.emit()

    def _takeGpuDesktopLaunchLog(self):
        # Do not hand long-lived GUI applications a short-lived Qt pipe.
        # Read only a bounded tail, then unlink the private log. Any child
        # holding it open can still write to its own valid file descriptor.
        from pathlib import Path

        filename = getattr(self, "_gpu_desktop_launch_log", None)
        self._gpu_desktop_launch_log = None
        if not filename:
            return ""
        path = Path(filename)
        try:
            with path.open("rb") as stream:
                stream.seek(0, 2)
                stream.seek(max(0, stream.tell() - 2048))
                return stream.read().decode(
                    "utf-8", errors="replace"
                ).strip()[-500:]
        except OSError:
            return ""
        finally:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass

    def _onGpuDesktopLaunchFinished(self, exit_code, exit_status):
        details = self._takeGpuDesktopLaunchLog()
        name = self._gpu_desktop_launch_app_label
        if (exit_status != QProcess.ExitStatus.NormalExit
                or exit_code != 0):
            self._gpu_launch_message = (
                "Could not open " + name + ": "
                + (details or "GPU launcher exited with status "
                   + str(exit_code))
            )
        else:
            self._gpu_launch_message = (
                "Open command completed for " + name
                + ". Graphics processor use is not yet verified."
            )
        self.gpuLaunchChanged.emit()

    def _onGpuDesktopLaunchError(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._takeGpuDesktopLaunchLog()
            self._gpu_launch_message = (
                "Unable to start the GPU launcher: "
                + self._gpu_desktop_launch_process.errorString()
            )
            self.gpuLaunchChanged.emit()

    @Slot(int, str)
    def launchApplicationOnGpu(self, gpu_index, app_id):
        # Do not block the Qt event loop while launching an application.
        process = getattr(self, "_gpu_desktop_launch_process", None)
        if (process is not None
                and process.state() != QProcess.ProcessState.NotRunning):
            self._gpu_launch_message = (
                "An application launch is still in progress."
            )
            self.gpuLaunchChanged.emit()
            return

        # Refresh first: GPU indices may change after hardware transitions.
        self.refreshGpuLauncher()
        state = json.loads(self._gpu_launch_json)
        if state.get("status") != "ok" or len(state.get("devices", [])) < 2:
            self._gpu_launch_message = (
                "GPU selection requires multiple available graphics GPUs."
            )
        elif gpu_index not in [
            item["index"] for item in state["devices"]
        ]:
            self._gpu_launch_message = "Selected GPU is no longer available."
        else:
            apps = {
                app["id"]: app for app in self._gpuLaunchApplications()
            }
            app = apps.get(app_id)
            if app is None:
                self._gpu_launch_message = (
                    "The selected application is unavailable."
                )
            elif not self._gpu_launch_helper.is_file():
                self._gpu_launch_message = "GPU launcher is not installed."
            else:
                if process is None:
                    process = QProcess(self)
                    process.setProcessChannelMode(
                        QProcess.ProcessChannelMode.MergedChannels
                    )
                    process.finished.connect(
                        self._onGpuDesktopLaunchFinished
                    )
                    process.errorOccurred.connect(
                        self._onGpuDesktopLaunchError
                    )
                    self._gpu_desktop_launch_process = process

                # The launched GUI may inherit stdio after the helper exits.
                # A private regular file avoids SIGPIPE from a closed Qt pipe.
                import os
                import tempfile

                fd, filename = tempfile.mkstemp(
                    prefix="iulinux-gpu-launch-", suffix=".log"
                )
                os.close(fd)
                self._gpu_desktop_launch_log = filename
                self._gpu_desktop_launch_app_label = app["label"]
                process.setStandardOutputFile(filename)
                # The process already uses MergedChannels, so stderr follows
                # stdout into the same persistent regular file.
                process.start(
                    str(self._gpu_launch_helper),
                    ["launch-desktop", "--gpu", str(gpu_index),
                     "--id", app["id"]],
                )
                self._gpu_launch_message = (
                    "Opening " + app["label"] + "…"
                )
        self.gpuLaunchChanged.emit()

    @Property(str, notify=graphicsHealthChanged)
    def graphicsHealthJson(self):
        return self._graphics_health_json

    def _publishGpuHealth(self, data):
        encoded = json.dumps(data, ensure_ascii=True, sort_keys=True)
        if self._graphics_health_json != encoded:
            self._graphics_health_json = encoded
            self.graphicsHealthChanged.emit()

    @Slot()
    def refreshGpuHealth(self):
        self._startGpuHealth(False)

    @Slot()
    def runActiveGpuDiagnostics(self):
        self._startGpuHealth(True)

    def _startGpuHealth(self, active):
        # Automatic refresh is passive; active probing requires a user action.
        if self._gpu_health_process.state() != QProcess.ProcessState.NotRunning:
            return
        if not self._gpu_health_helper.is_file():
            self._publishGpuHealth({
                "probe_status": "not-installed",
                "message": "GPU Health diagnostic is not installed on this system.",
                "devices": [],
            })
            return
        self._gpu_health_timed_out = False
        args = [str(self._gpu_health_helper)]
        if active:
            args.append("--active")
        self._gpu_health_process.start("/usr/bin/python3", args)
        self._gpu_health_watchdog.start(25000)

    @Slot()
    def _onGpuHealthTimeout(self):
        if self._gpu_health_process.state() != QProcess.ProcessState.NotRunning:
            self._gpu_health_timed_out = True
            self._gpu_health_process.kill()

    def _onGpuHealthError(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._gpu_health_watchdog.stop()
            self._publishGpuHealth({
                "probe_status": "failed",
                "message": "Unable to start GPU Health diagnostic.",
                "devices": [],
            })

    def _onGpuHealthFinished(self, exit_code, exit_status):
        self._gpu_health_watchdog.stop()
        if self._gpu_health_timed_out:
            self._publishGpuHealth({
                "probe_status": "timeout",
                "message": "GPU diagnostic exceeded 25 seconds.",
                "devices": [],
            })
            return
        if exit_code != 0 or exit_status != QProcess.ExitStatus.NormalExit:
            self._publishGpuHealth({
                "probe_status": "failed",
                "message": "GPU Health diagnostic failed; see system logs.",
                "devices": [],
            })
            return
        try:
            raw = bytes(self._gpu_health_process.readAllStandardOutput())
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("devices"), list):
                raise ValueError("Unexpected diagnostic result")
            if data.get("schema_version") != 2 or data.get("read_only") is not True:
                raise ValueError("Unexpected diagnostic schema")
            data["probe_status"] = "ok"
            self._publishGpuHealth(data)
        except (UnicodeDecodeError, ValueError, TypeError):
            self._publishGpuHealth({
                "probe_status": "invalid-output",
                "message": "GPU Health returned unrecognized data.",
                "devices": [],
            })

    @Slot(str)
    def openKdeSettingsModule(self, module):
        self._openKdeConfiguration(module)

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

    @Property(str, notify=powerProfilesChanged)
    def powerProviderJson(self):
        return json.dumps(self._power_provider, sort_keys=True)

    def _applyPowerProvider(self, state):
        keys = ('provider', 'owner', 'profiles', 'current_profile', 'native_ac_profile',
                'native_battery_profile', 'generic_writes', 'native_switching_verified',
                'native_cli_available')
        provider = {key: state.get(key) for key in keys}
        provider['reason'] = state.get('provider_reason', state.get('reason', ''))
        supported = set(provider['profiles'] or []) if provider['generic_writes'] else set()
        if provider != self._power_provider or supported != self._supported_power_profiles:
            self._power_provider = provider
            self._supported_power_profiles = supported
            self.powerProfilesChanged.emit()
            self.telemetryChanged.emit()

    @Slot()
    def refreshPowerProfiles(self):
        if getattr(self, '_power_provider_probe', None) is not None:
            return
        process = QProcess(self)
        self._power_provider_probe = process
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)

        def finish(state):
            if self._power_provider_probe is not process:
                return
            self._power_provider_probe = None
            watchdog.stop()
            self._applyPowerProvider(state)
            process.deleteLater()

        def completed(code, exit_status):
            try:
                if code != 0 or exit_status != QProcess.ExitStatus.NormalExit:
                    raise ValueError('Power provider probe failed')
                state = json.loads(bytes(process.readAllStandardOutput()).decode('utf-8'))
                if not isinstance(state, dict):
                    raise ValueError('Invalid provider response')
            except (ValueError, UnicodeError) as exc:
                state = {'provider': 'unsupported', 'reason': str(exc)}
            finish(state)

        def failed(error):
            if error == QProcess.ProcessError.FailedToStart:
                finish({'provider': 'unsupported', 'reason': process.errorString()})

        process.finished.connect(completed)
        process.errorOccurred.connect(failed)
        watchdog.timeout.connect(process.kill)
        process.start(str(self._power_automation_script), ['provider'])
        watchdog.start(15000)

    def _set_error(self, text):
        if self._action_error == text:
            return

        self._action_error = text
        self.actionErrorChanged.emit()

    @Property(str, notify=appearanceBackupChanged)
    def appearanceBackupsJson(self):
        return self._appearance_backups

    @Property(str, notify=appearanceBackupChanged)
    def appearanceBackupPreviewJson(self):
        return self._appearance_backup_preview

    @Property(str, notify=appearanceBackupChanged)
    def appearanceBackupMessage(self):
        return self._appearance_backup_message

    def _appearanceBackupStore(self):
        from appearance_backup import BackupStore
        return BackupStore()

    @Slot()
    def clearAppearanceBackupPreview(self):
        if self._appearance_backup_preview != '{}':
            self._appearance_backup_preview = '{}'
            self.appearanceBackupChanged.emit()

    @Slot()
    def refreshAppearanceBackups(self):
        self._appearance_backup_preview = '{}'
        try:
            self._appearance_backups = json.dumps(self._appearanceBackupStore().list())
            self._appearance_backup_message = 'Local appearance backups only (latest 100).'
        except (OSError, ValueError) as exc:
            self._appearance_backups = '[]'
            self._appearance_backup_message = str(exc)
        self.appearanceBackupChanged.emit()

    @Slot()
    def createAppearanceBackup(self):
        self._appearance_backup_preview = '{}'
        try:
            store = self._appearanceBackupStore()
            name = store.create()
            self._appearance_backup_message = 'Backup created: ' + name
            self._appearance_backups = json.dumps(store.list())
        except (OSError, ValueError) as exc:
            self._appearance_backup_message = str(exc)
        self.appearanceBackupChanged.emit()

    @Slot(str, str)
    def previewAppearanceBackup(self, backup, name):
        self._appearance_backup_preview = '{}'
        try:
            preview = self._appearanceBackupStore().preview(backup, name)
            self._appearance_backup_preview = json.dumps(preview)
            self._appearance_backup_message = 'Preview ready. Restore only if you recognize this backup.'
        except (OSError, ValueError) as exc:
            self._appearance_backup_message = str(exc)
        self.appearanceBackupChanged.emit()

    @Slot()
    def restoreAppearanceBackup(self):
        preview = json.loads(self._appearance_backup_preview)
        self._appearance_backup_preview = '{}'
        if not preview:
            return
        try:
            store = self._appearanceBackupStore()
            result = store.restore(preview['backup'], preview['file'], preview['token'])
            self._appearance_backup_message = ('File restored and verified. Sign out and back in. ' if result['verified'] else 'File replacement occurred but readback was not verified. Inspect recovery before continuing. ') + 'Recovery: ' + result['recovery']
            try:
                self._appearance_backups = json.dumps(store.list())
            except (OSError, ValueError):
                self._appearance_backup_message += ' Backup list refresh failed.'
        except (OSError, ValueError) as exc:
            self._appearance_backup_message = str(exc)
        self.appearanceBackupChanged.emit()

    @Property(str, notify=systemHealthChanged)
    def systemHealthJson(self):
        return self._health_json

    @Property(bool, notify=systemHealthChanged)
    def systemHealthBusy(self):
        return self._health_busy

    @Property(str, notify=systemHealthChanged)
    def systemHealthMessage(self):
        return self._health_message

    @Slot()
    def refreshSystemHealth(self):
        self._startSystemHealth(False)

    @Slot()
    def refreshActiveThermalHealth(self):
        self._startSystemHealth(True)

    @Slot()
    def refreshActiveAIHealth(self):
        self._startSystemHealth(False, active_ai=True)

    def _startSystemHealth(self, active_thermal, active_ai=False):
        if self._health_busy or self._health_process.state() != QProcess.ProcessState.NotRunning:
            return
        self._health_busy = True
        self._health_json = '{}'
        self._health_message = 'Collecting read-only diagnostics…'
        self.systemHealthChanged.emit()
        self._health_watchdog.start(35000)
        self._health_process.start('/usr/lib/iulinux/iulinux-system-health', (['--active-thermal'] if active_thermal else []) + (['--active-ai'] if active_ai else []))

    def _healthError(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._health_watchdog.stop()
            self._health_busy = False
            self._health_json = '{}'
            self._health_message = 'Unable to start System Health collector.'
            self.systemHealthChanged.emit()

    def _healthFinished(self, code, status):
        self._health_watchdog.stop()
        self._health_busy = False
        self._health_json = '{}'
        self._health_message = 'System Health collection failed or timed out.'
        output = bytes(self._health_process.readAllStandardOutput())
        if code == 0 and status == QProcess.ExitStatus.NormalExit and len(output) <= 49152:
            try:
                report = json.loads(output)
                if (report.get('schema_version') != 1 or not isinstance(report.get('collected_at'), str)
                        or not isinstance(report.get('checks'), list) or len(report['checks']) != 19
                        or not all(isinstance(item, dict) and set(item) == {'label', 'state', 'detail'}
                                   and all(isinstance(item[key], str) for key in item)
                                   and item['state'] in {'ok', 'attention', 'unknown', 'info'}
                                   for item in report['checks'])):
                    raise ValueError('Invalid health report')
                self._health_json = json.dumps({key: report[key] for key in ('schema_version', 'collected_at', 'checks')})
                self._health_message = 'Snapshot collected. Unknown checks are not evidence of a healthy system.'
            except (ValueError, TypeError, AttributeError):
                self._health_message = 'System Health collector returned an invalid report.'
        self.systemHealthChanged.emit()

    @Slot()
    def exportSystemHealth(self):
        if self._health_busy or self._health_json == '{}':
            return
        path = None
        try:
            directory = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
            if not directory or not Path(directory).is_dir():
                directory = str(Path.home())
            # Exclusive creation, private permissions; never overwrite another report.
            fd, path = tempfile.mkstemp(prefix='iulinux-system-health-', suffix='.json', dir=directory)
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                stream.write(json.dumps(json.loads(self._health_json), indent=2) + '\n')
            self._health_message = 'Report saved: ' + path
        except (OSError, ValueError):
            if path:
                try:
                    os.unlink(path)
                except OSError:
                    pass
            self._health_message = 'Unable to export report.'
        self.systemHealthChanged.emit()

    def _startStatusProbe(self, name, executable, timeout_ms, callback, on_failure=None):
        if not hasattr(self, "_status_probes"):
            self._status_probes = {}

        if name in self._status_probes:
            return

        process = QProcess(self)
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)

        state = {"timed_out": False}
        self._status_probes[name] = process

        def cleanup():
            if self._status_probes.get(name) is not process:
                return False
            self._status_probes.pop(name, None)
            watchdog.stop()
            process.deleteLater()
            return True

        def finished(exit_code, exit_status):
            output = bytes(process.readAllStandardOutput())
            if not cleanup():
                return

            if (state["timed_out"] or exit_code != 0
                    or exit_status != QProcess.ExitStatus.NormalExit):
                if on_failure is not None:
                    on_failure()
                return

            try:
                callback(json.loads(output.decode("utf-8")))
            except Exception as exc:
                print("IULinux telemetry error:", name, exc)
                if on_failure is not None:
                    on_failure()

        def failed(error):
            if error == QProcess.ProcessError.FailedToStart and cleanup():
                if on_failure is not None:
                    on_failure()

        def timed_out():
            state["timed_out"] = True
            process.kill()

        process.finished.connect(finished)
        process.errorOccurred.connect(failed)
        watchdog.timeout.connect(timed_out)

        watchdog.start(timeout_ms)
        process.start(executable, [])

    def _refreshReport(self, name, helper, timeout_ms, fallback, attribute, signal):
        """Run read-only page probes without blocking the Qt event loop."""
        def publish(report):
            if not isinstance(report, dict):
                report = fallback
            serialized = json.dumps(report, sort_keys=True, separators=(",", ":"))
            if serialized != getattr(self, attribute):
                setattr(self, attribute, serialized)
                signal.emit()

        self._startStatusProbe(
            name, str(helper), timeout_ms, publish,
            on_failure=lambda: publish(fallback),
        )

    @Slot()
    def refresh(self):
        self._startStatusProbe(
            "performance",
            "/usr/lib/iulinux/iulinux-performance-status",
            1000,
            self._applyPerformanceData,
        )

    def _applyPerformanceData(self, data):
        try:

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
        self._startStatusProbe(
            "graphics",
            "/usr/lib/iulinux/iulinux-graphics-status",
            2000,
            self._applyGraphicsData,
        )

    def _applyGraphicsData(self, data):
        try:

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

        if self._manual_power_process is not None:
            return
        process = QProcess(self)
        self._manual_power_process = process
        watchdog = QTimer(process)
        watchdog.setSingleShot(True)

        def finish(error):
            if self._manual_power_process is not process:
                return
            self._manual_power_process = None
            watchdog.stop()
            self._set_error(error)
            process.deleteLater()
            self.refreshPowerProfiles()
            self.refreshPowerAutomation()
            self.refresh()

        def completed(code, exit_status):
            error = bytes(process.readAllStandardError()).decode('utf-8', errors='replace').strip()
            finish('' if code == 0 and exit_status == QProcess.ExitStatus.NormalExit
                   else error or 'Unable to change power profile')

        def failed(error):
            if error == QProcess.ProcessError.FailedToStart:
                finish(process.errorString())

        process.finished.connect(completed)
        process.errorOccurred.connect(failed)
        watchdog.timeout.connect(process.kill)
        process.start(str(self._power_automation_script), ['manual', profile])
        watchdog.start(22000)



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
        "health": 13,
        "system-health": 13,
        "backup": 14,
        "recovery": 14,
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

QTimer.singleShot(0, backend.notifyNewFeatures)

sys.exit(app.exec())
