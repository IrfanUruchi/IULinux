"""Synthetic hwmon regression tests; never read real thermal sensors."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
REL = 'usr/lib/iulinux/'
BASE = ROOT / 'overlay' / REL
loader = importlib.machinery.SourceFileLoader('thermal_health', str(BASE / 'iulinux-system-health'))
spec = importlib.util.spec_from_loader(loader.name, loader)
h = importlib.util.module_from_spec(spec)
loader.exec_module(h)


class TestThermalHealth(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.count = 0

    def device(self, driver, **attrs):
        path = self.root / f'hwmon{self.count}'
        self.count += 1
        path.mkdir()
        (path / 'name').write_text(driver)
        for name, value in attrs.items():
            (path / name).write_text(str(value))
        return path

    def report(self, active=False):
        return {r['label']: r for r in h.thermal(self.root, active=active)}

    def test_cpu_device_specific_limits(self):
        self.device('coretemp', temp1_input=95000, temp1_max=90000, temp1_crit=100000)
        self.device('k10temp', temp1_input=95000, temp1_crit=105000)
        r = self.report()['CPU temperatures']
        self.assertEqual(r['state'], 'attention')
        self.assertIn('coretemp #1 temp1: 95.0 °C; max 90.0 °C, crit 100.0 °C; at/above max', r['detail'])
        self.assertIn('k10temp #1 temp1: 95.0 °C; crit 105.0 °C', r['detail'])
        self.assertNotIn('at/above crit', r['detail'])

    def test_missing_limits_no_generic_threshold(self):
        self.device('coretemp', temp1_input=98000)
        r = self.report()['CPU temperatures']
        self.assertEqual(r['state'], 'info')
        self.assertIn('upper limits unavailable', r['detail'])

    def test_platform_and_multiple_channels(self):
        self.device('acpitz', temp1_input=45000, temp2_input=46000)
        self.device('acpitz', temp1_input=47000)
        r = self.report()['Platform temperatures']['detail']
        for part in ('acpitz #1 temp1', 'acpitz #1 temp2', 'acpitz #2 temp1'):
            self.assertIn(part, r)

    def test_passive_does_not_read_gpu_or_nvme_attributes(self):
        gpu = self.device('amdgpu', temp1_input=42000)
        disk = self.device('nvme', temp1_input=36000)
        with mock.patch.object(h, 'sensor_text', wraps=h.sensor_text) as read:
            r = self.report()
        for call in read.call_args_list:
            path = call.args[0]
            if path.parent in (gpu, disk):
                self.assertEqual(path.name, 'name')
        self.assertIn('Not queried automatically', r['GPU temperatures']['detail'])
        self.assertEqual(r['NVMe temperatures']['state'], 'unknown')

    def test_explicit_gpu_nvme(self):
        self.device('amdgpu', temp1_input=74500, temp1_crit=100000)
        self.device('nvme', temp1_input=68000, temp1_max=65000)
        r = self.report(True)
        self.assertIn('74.5 °C', r['GPU temperatures']['detail'])
        self.assertEqual(r['NVMe temperatures']['state'], 'attention')

    def test_fault_and_alarm(self):
        self.device('coretemp', temp1_input=60000, temp1_fault=1, temp2_input=50000, temp2_crit_alarm=1)
        r = self.report()['CPU temperatures']
        self.assertEqual(r['state'], 'attention')
        self.assertIn('sensor fault', r['detail'])
        self.assertNotIn('60.0 °C', r['detail'])
        self.assertIn('hardware alarm reported', r['detail'])

    def test_malformed_unavailable(self):
        self.device('coretemp', temp1_input='invalid', temp2_input=999999999, temp3_input=10000, temp3_crit='NaN')
        r = self.report()['CPU temperatures']
        self.assertEqual(r['state'], 'unknown')
        self.assertEqual(r['detail'].count('reading unavailable'), 2)
        self.assertIn('upper limits unavailable', r['detail'])

    def test_unknown_driver_and_privacy(self):
        self.device('secret-serial-123', temp1_input=99000)
        self.device('coretemp', temp1_input=45000, temp1_label='private device identifier')
        report = json.dumps(self.report(True))
        self.assertNotIn('secret-serial', report)
        self.assertNotIn('private device', report)

    def test_truncation_and_report_size(self):
        for drivers in h.THERMAL_DRIVERS.values():
            self.device(sorted(drivers)[0], **{f'temp{i}_{suffix}': value for i in range(1, 35) for suffix, value in [('input', 105000), ('max', 80000), ('crit', 90000), ('emergency', 100000), ('alarm', 1)]})
        report = self.report(True)
        for item in report.values():
            self.assertIn('Additional channels omitted', item['detail'])
            self.assertEqual(len(item['detail'].splitlines()) - 1, h.THERMAL_LIMIT)
        self.assertLess(len(json.dumps(report).encode()), 30000)

    def test_empty_and_missing_root(self):
        self.assertTrue(all(r['state'] == 'unknown' for r in self.report(True).values()))
        self.assertTrue(all(r['state'] == 'unknown' for r in h.thermal(self.root / 'missing', True)))

    def test_ui_and_package_contract(self):
        for name in ('iulinux-system-health', 'settings/main.py', 'settings/pages/SystemHealthPage.qml'):
            assert_contract(self, ROOT, REL + name)
        main = (ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux' / 'settings/main.py').read_text()
        self.assertIn("len(report['checks']) != 19", main)
        self.assertIn("['--active-thermal'] if active_thermal else []", main)
        self.assertIn('self._startSystemHealth(False)', main)
        self.assertIn('refreshActiveThermalHealth()', (ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux' / 'settings/pages/SystemHealthPage.qml').read_text())


if __name__ == '__main__':
    unittest.main()
