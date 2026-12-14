"""Isolated tests of native Settings routing; no Qt or hardware required."""
import ast
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/settings/main.py'


def load_router():
    tree = ast.parse(SETTINGS.read_text())
    source = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                  and n.name == 'SystemBackend')
    names = {'_setKdeNavigationError', 'clearKdeNavigationError',
             'openKdeSystemSettings', '_openKdeConfiguration',
             '_launchKdeConfiguration', '_pollKdeConfiguration',
             'refreshNativeSettings', '_queuePageRefresh', 'openKdeSettingsModule',
             'openDisplayConfiguration', 'openAudioConfiguration',
             'openNetworkConfiguration', 'openBluetoothConfiguration',
             '_openStorageKcm', '_openInputKcm', '_openAppearanceKcm'}
    body = []
    for node in source.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            node.decorator_list = []
            body.append(node)
        elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name)
                and t.id == '_KDE_MODULES' for t in node.targets):
            body.append(node)
    source.body = body
    module = ast.fix_missing_locations(ast.Module(body=[source], type_ignores=[]))
    timer = Mock()
    ns = {'QObject': object, 'subprocess': subprocess, 'QTimer': timer}
    exec(compile(module, str(SETTINGS), 'exec'), ns)
    return ns['SystemBackend'], timer


class TestKdeSettingsNavigation(unittest.TestCase):
    def setUp(self):
        cls, self.timer = load_router()
        self.backend = cls()
        self.backend._kde_navigation_error = ''
        self.backend._kde_processes = {}
        self.backend._kde_process_timer = Mock()
        self.backend.kdeNavigationErrorChanged = Mock()
        self.backend._active_page = 2
        self.backend._page_generation = 0
        for name in ('refreshDisplay', 'refreshPowerProfiles', 'refreshPowerAutomation',
                     'refreshConnectivity', 'refreshAudio', 'refreshAppearance',
                     'refreshInput', 'refreshStorageDetails'):
            setattr(self.backend, name, Mock())

    @patch('subprocess.Popen')
    def test_allowlisted_route_uses_absolute_executable(self, popen):
        self.backend.openDisplayConfiguration()
        self.assertEqual(popen.call_args.args[0], ['/usr/bin/kcmshell6', 'kcm_kscreen'])
        self.assertTrue(popen.call_args.kwargs['start_new_session'])
        self.backend._kde_process_timer.start.assert_called_once()

    @patch('subprocess.Popen')
    def test_reject_arbitrary_module(self, popen):
        self.backend.openKdeSettingsModule('--help')
        popen.assert_not_called()
        self.assertIn('Unsupported', self.backend._kde_navigation_error)

    @patch('subprocess.Popen')
    def test_systemsettings_route(self, popen):
        self.backend.openKdeSystemSettings()
        self.assertEqual(popen.call_args.args[0], ['/usr/bin/systemsettings'])

    @patch('subprocess.Popen')
    def test_launch_failure(self, popen):
        popen.side_effect = FileNotFoundError('missing executable')
        self.backend.openAudioConfiguration()
        self.assertIn('missing executable', self.backend._kde_navigation_error)
        self.assertFalse(self.backend._kde_processes)

    @patch('subprocess.Popen')
    def test_duplicate_running_window(self, popen):
        popen.return_value.poll.return_value = None
        self.backend.openNetworkConfiguration()
        self.backend.openNetworkConfiguration()
        popen.assert_called_once()
        self.assertIn('already open', self.backend._kde_navigation_error)

    @patch('subprocess.Popen')
    def test_failed_child_is_reaped_and_reported(self, popen):
        popen.return_value.poll.return_value = 1
        self.backend.openDisplayConfiguration()
        self.backend._pollKdeConfiguration()
        self.assertIn('status 1', self.backend._kde_navigation_error)
        self.assertFalse(self.backend._kde_processes)
        self.backend._kde_process_timer.stop.assert_called_once()
        self.assert_queued_refresh('refreshDisplay')

    @patch('subprocess.Popen')
    def test_successful_child_refreshes_current_page(self, popen):
        popen.return_value.poll.return_value = 0
        self.backend.openDisplayConfiguration()
        self.backend._active_page = 5
        self.backend._pollKdeConfiguration()
        self.assert_queued_refresh('refreshAudio')
        self.assertEqual(self.backend._kde_navigation_error, '')

    def queued_callback(self):
        self.timer.singleShot.assert_called_once()
        delay, callback = self.timer.singleShot.call_args.args
        self.assertEqual(delay, 0)
        self.assertTrue(callable(callback))
        return callback

    def assert_queued_refresh(self, name):
        callback = self.queued_callback()
        refresh = getattr(self.backend, name)
        refresh.assert_not_called()
        callback()
        refresh.assert_called_once_with()

    def test_stale_page_refresh_is_discarded(self):
        self.backend.refreshNativeSettings()
        callback = self.queued_callback()
        self.backend._active_page = 5
        self.backend._page_generation += 1
        callback()
        self.backend.refreshDisplay.assert_not_called()
        self.backend.refreshAudio.assert_not_called()

    def test_minimized_page_refresh_is_discarded(self):
        self.backend.refreshNativeSettings()
        callback = self.queued_callback()
        self.backend._active_page = -1
        callback()
        self.backend.refreshDisplay.assert_not_called()

    def test_minimized_page_schedules_no_native_probe(self):
        self.backend._active_page = -1
        self.backend.refreshNativeSettings()
        self.timer.singleShot.assert_not_called()

    def test_no_native_probe_for_unrelated_page(self):
        self.backend._active_page = 10
        self.backend.refreshNativeSettings()
        self.timer.singleShot.assert_not_called()

    def test_package_copies_match(self):
        package = ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/settings'
        for name in ('main.py', 'Main.qml', 'pages/PowerBatteryPage.qml'):
            assert_contract(self, ROOT, 'usr/lib/iulinux/settings/' + name)
