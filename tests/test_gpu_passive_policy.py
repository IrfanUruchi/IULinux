import ast
import importlib.machinery
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'overlay/usr/lib/iulinux'
PKG = ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux'


def load(name):
    loader = importlib.machinery.SourceFileLoader(name, str(LIB / name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


inventory = load('iulinux-gpu-inventory')
health = load('iulinux-gpu-health')


def device(root, bdf, vendor, cls='0x030000', runtime=None, driver=None):
    d = root / 'bus/pci/devices' / bdf
    d.mkdir(parents=True)
    for name, value in [('class', cls), ('vendor', vendor), ('device', '0x1234')]:
        (d / name).write_text(value)
    if runtime is not None:
        (d / 'power').mkdir()
        (d / 'power/runtime_status').write_text(runtime)
    if driver:
        (d / 'driver').symlink_to(root / 'drivers' / driver)
    return d


class TestGpuPassivePolicy(unittest.TestCase):
    def test_mixed_and_unbound_devices(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            device(root, '0000:00:02.0', '0x8086', runtime='active', driver='xe')
            device(root, '0000:01:00.0', '0x10de', '0x030200', 'suspended', 'nvidia')
            device(root, '0000:02:00.0', '0x1002', '0x038000')
            device(root, '0000:03:00.0', '0x1234', '0x030100', 'invalid')
            device(root, '0000:04:00.0', '0x8086', '0x020000')
            report = inventory.inventory(root, root)
            self.assertEqual(report['gpu_count'], 4)
            self.assertEqual([d['vendor'] for d in report['devices']], ['Intel','NVIDIA','AMD','Unknown'])
            self.assertEqual([d['runtime_pm_status'] for d in report['devices']], ['active','suspended','unknown','unknown'])
            self.assertIsNone(report['devices'][2]['kernel_driver'])

    def base(self, vendor='NVIDIA', driver='nvidia'):
        return {'gpu_count': 1, 'topology': 'single-gpu', 'devices': [{
            'pci_address': '0000:01:00.0', 'vendor': vendor, 'kernel_driver': driver,
            'render_nodes': [], 'accessible_render_nodes': [], 'runtime_pm_status': 'suspended'}]}

    def test_passive_never_runs_active_tools(self):
        with patch.object(health, 'run', side_effect=AssertionError('active probe')):
            report = health.collect(self.base())
        self.assertEqual(report['probe_mode'], 'passive')
        self.assertEqual(report['nvidia']['probe_status'], 'not-requested')
        self.assertIsNone(report['vulkan']['hardware_device_count'])
        self.assertFalse(report['devices'][0]['nvidia_management_verified'])

    def test_active_nvidia_explicit(self):
        results = [{'status':'ok','output':'GPU0:\n deviceName = Sample\n deviceType = PHYSICAL_DEVICE_TYPE_DISCRETE_GPU'},
                   {'status':'ok','output':'00000000:01:00.0, Sample, 600, 8192'}]
        with patch.object(health, 'run', side_effect=results) as run:
            report = health.collect(self.base(), active=True)
        self.assertEqual([c.args[0][0] for c in run.call_args_list], ['vulkaninfo','nvidia-smi'])
        self.assertEqual(report['probe_mode'], 'active')
        self.assertTrue(report['devices'][0]['nvidia_management_verified'])
        self.assertFalse(report['devices'][0]['cuda_compute_verified'])
        self.assertEqual(report['vulkan']['hardware_device_count'], 1)

    def test_no_nvidia_probe_for_other_drivers(self):
        for vendor, driver in [('AMD','amdgpu'), ('Intel','i915'), ('NVIDIA','nouveau'), ('NVIDIA',None)]:
            with self.subTest(vendor=vendor, driver=driver), patch.object(health,'run',return_value={'status':'failed','output':''}) as run:
                report = health.collect(self.base(vendor,driver),active=True)
                self.assertEqual(run.call_count,1)
                self.assertEqual(run.call_args.args[0][0], 'vulkaninfo')
                self.assertIsNone(report['vulkan']['hardware_device_count'])

    def test_empty_inventory(self):
        with patch.object(health, 'run', side_effect=AssertionError('unexpected probe')):
            report = health.collect({'gpu_count':0,'topology':'no-gpu-detected','devices':[]}, active=True)
        self.assertEqual(report['devices'], [])

    def test_panel_never_reads_live_utilization(self):
        tree = ast.parse((LIB/'iulinux-performance-status').read_text())
        fn = next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='read_gpu')
        self.assertFalse(any(isinstance(x,ast.Constant) and x.value=='gpu_busy_percent' for x in ast.walk(fn)))

    def test_ui_has_distinct_passive_active_routes(self):
        tree = ast.parse((ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux' / 'settings/main.py').read_text())
        for name, expected in [('refreshGpuHealth',False),('runActiveGpuDiagnostics',True)]:
            fn = next(x for x in ast.walk(tree) if isinstance(x,ast.FunctionDef) and x.name==name)
            call=fn.body[0].value
            self.assertEqual(call.func.attr, '_startGpuHealth')
            self.assertIs(call.args[0].value,expected)
        qml = (ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux' / 'settings/pages/PerformancePage.qml').read_text()
        self.assertIn('onClicked: page.backend.runActiveGpuDiagnostics()',qml)

    def test_partial_switcheroo_response_fails_closed(self):
        from unittest.mock import MagicMock
        tree = ast.parse((LIB/'iulinux-graphics-status').read_text())
        fn = next(x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == 'switcheroo_state')
        ns = {'dbus': MagicMock()}
        ns['dbus'].Interface.return_value.Get.side_effect = [True, RuntimeError('D-Bus disconnected')]
        exec(compile(ast.Module(body=[fn], type_ignores=[]), '<graphics-status>', 'exec'), ns)
        self.assertEqual(ns['switcheroo_state'](), {'available': False, 'dual_gpu': False, 'gpus': []})

    def test_invalid_asus_current_state_blocks_controls(self):
        tree = ast.parse((LIB/'iulinux-graphics-status').read_text())
        fn = next(x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == 'asus_armoury_state')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, value in [('dgpu_disable', 'unexpected'), ('gpu_mux_mode', '1')]:
                d = root/name
                d.mkdir()
                (d/'current_value').write_text(value)
                (d/'possible_values').write_text('0;1')
            ns = {'Path': lambda _: root, 'read_text': lambda p: p.read_text().strip()}
            exec(compile(ast.Module(body=[fn], type_ignores=[]), '<graphics-status>', 'exec'), ns)
            self.assertFalse(ns['asus_armoury_state']()['available'])
            self.assertEqual(ns['asus_armoury_state']()['supported_modes'], [])

    def test_package_copies_match(self):
        for name in ['iulinux-gpu-inventory','iulinux-gpu-health','iulinux-graphics-status','iulinux-performance-status','settings/main.py','settings/pages/PerformancePage.qml']:
            assert_contract(self, ROOT, 'usr/lib/iulinux/' + name)


if __name__ == '__main__':
    unittest.main()
