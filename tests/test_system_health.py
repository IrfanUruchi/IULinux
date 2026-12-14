"""Read-only health summary regression tests; no actual package or service actions."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import unittest
from unittest import mock

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
REL = 'usr/lib/iulinux/'
BASE = ROOT / 'overlay' / REL
loader = importlib.machinery.SourceFileLoader('system_health', str(BASE / 'iulinux-system-health'))
spec = importlib.util.spec_from_loader(loader.name, loader)
h = importlib.util.module_from_spec(spec)
loader.exec_module(h)


class TestSystemHealth(unittest.TestCase):
    def test_failed_service_names_not_exported(self):
        with mock.patch.object(h, 'run', side_effect=[(1, 'degraded\n'), (0, 'secret-user.service loaded failed failed private description\n')]):
            checks = h.services()
        self.assertEqual([c['state'] for c in checks], ['attention', 'attention'])
        self.assertIn('1 failed', checks[1]['detail'])
        self.assertNotIn('secret-user', json.dumps(checks))

    def test_service_error_is_unknown(self):
        with mock.patch.object(h, 'run', return_value=(1, 'private error')):
            self.assertTrue(all(c['state'] == 'unknown' for c in h.services()))

    def test_package_names_and_raw_audit_are_not_exported(self):
        with mock.patch.object(h, 'run', side_effect=[(0, 'private package report'), (0, 'Listing...\nsecret-package/resolute 2 amd64 [upgradable from: 1]\n')]):
            checks = h.packages()
        self.assertEqual(checks[0]['state'], 'attention')
        self.assertIn('1 upgradable', checks[1]['detail'])
        self.assertNotIn('secret-package', json.dumps(checks))
        self.assertNotIn('private package', json.dumps(checks))

    def test_package_failure_not_zero_updates(self):
        with mock.patch.object(h, 'run', return_value=(None, '')):
            checks = h.packages()
        self.assertEqual([c['state'] for c in checks[:2]], ['unknown', 'unknown'])

    def test_malformed_update_list(self):
        with mock.patch.object(h, 'run', side_effect=[(0, ''), (0, 'unexpected output')]):
            self.assertEqual(h.packages()[1]['state'], 'unknown')

    def test_low_storage_and_unavailable_storage(self):
        with mock.patch.object(h.os, 'statvfs', return_value=mock.Mock(f_blocks=100, f_bavail=5, f_frsize=4096)):
            self.assertEqual(h.storage()['state'], 'attention')
        with mock.patch.object(h.os, 'statvfs', side_effect=PermissionError):
            self.assertEqual(h.storage()['state'], 'unknown')

    def test_power_conflict_uses_passive_provider(self):
        module = mock.Mock()
        module.provider_report.return_value = {'provider': 'conflict', 'reason': 'private host data'}
        with mock.patch.object(h.importlib.util, 'module_from_spec', return_value=module), mock.patch.object(h.importlib.machinery.SourceFileLoader, 'exec_module'):
            result = h.power()
        module.provider_report.assert_called_once_with(query=False)
        self.assertEqual(result['state'], 'attention')
        self.assertNotIn('private', json.dumps(result))

    def test_command_timeout(self):
        with mock.patch.object(h.subprocess, 'run', side_effect=h.subprocess.TimeoutExpired('x', 4)) as run:
            self.assertEqual(h.run('/usr/bin/systemctl', 'is-system-running'), (None, ''))
        self.assertEqual(run.call_args.kwargs['timeout'], 4)
        self.assertNotIn('shell', run.call_args.kwargs)

    def test_package_copies_and_page_registration(self):
        for name in ('iulinux-system-health', 'settings/main.py', 'settings/Main.qml', 'settings/pages/SystemHealthPage.qml'):
            a = BASE / name
            b = ROOT / 'packaging/iulinux-desktop/rootfs' / REL / name
            assert_contract(self, ROOT, REL + name)
        self.assertTrue((BASE / 'iulinux-system-health').stat().st_mode & 0o100)
        self.assertIn('"health": 13', (ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux' / 'settings/main.py').read_text())
        self.assertIn('Pages.SystemHealthPage', (ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux' / 'settings/Main.qml').read_text())


if __name__ == '__main__':
    unittest.main()
