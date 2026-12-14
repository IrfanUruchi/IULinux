import importlib.machinery
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
REL = Path('usr/lib/iulinux/iulinux-system-health')
loader = importlib.machinery.SourceFileLoader('ai_health', str(ROOT / 'overlay' / REL))
spec = importlib.util.spec_from_loader(loader.name, loader)
h = importlib.util.module_from_spec(spec)
loader.exec_module(h)

class TestAIHealth(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.proc = self.root / 'proc'
        self.sys = self.root / 'sys'
        self.dev = self.root / 'dev'
        self.proc.mkdir()
        (self.sys / 'bus/pci/devices').mkdir(parents=True)
        (self.sys / 'class/accel').mkdir(parents=True)
        self.dev.mkdir()

    def gpu(self, name, driver, memory=None):
        p = self.sys / 'bus/pci/devices' / name
        p.mkdir()
        (p / 'class').write_text('0x030000')
        (p / 'driver').symlink_to('/drivers/' + driver)
        if memory is not None:
            (p / 'mem_info_vram_total').write_text(str(memory))
        return p

    def report(self, active=False):
        return {r['label']: r for r in h.ai_inventory(self.proc, self.sys, self.dev, active)}

    def test_common_flags(self):
        (self.proc / 'cpuinfo').write_text('flags : avx avx2 privateflag\nflags : avx\n')
        text = self.report()['AI CPU capabilities']['detail']
        self.assertIn('avx;', text)
        self.assertNotIn('avx2', text)
        self.assertNotIn('privateflag', text)

    def test_arm_flags(self):
        (self.proc / 'cpuinfo').write_text('Features : asimd i8mm\n')
        self.assertIn('asimd, i8mm', self.report()['AI CPU capabilities']['detail'])

    def test_memory_units(self):
        (self.proc / 'meminfo').write_text('MemTotal: 16777216 kB\nMemAvailable: 8388608 kB\n')
        self.assertIn('16.00 GiB total; 8.00 GiB', self.report()['AI system memory']['detail'])

    def test_bad_memory(self):
        (self.proc / 'meminfo').write_text('MemTotal: 1 kB\nMemAvailable: 2 kB\n')
        self.assertEqual(self.report()['AI system memory']['state'], 'unknown')

    def test_passive_never_reads_vram_or_runs_tools(self):
        self.gpu('private-id', 'amdgpu', 8*2**30)
        self.gpu('private-id2', 'nvidia')
        with mock.patch.object(h, 'run') as run, mock.patch.object(h, 'sensor_text', wraps=h.sensor_text) as read:
            report = self.report()
        run.assert_not_called()
        self.assertNotIn('mem_info_vram_total', [x.args[0].name for x in read.call_args_list])
        self.assertNotIn('private-id', json.dumps(report))
        self.assertIn('amdgpu: 1, nvidia: 1', report['AI GPU interfaces']['detail'])

    def test_active_memory(self):
        self.gpu('a', 'amdgpu', 8*2**30)
        self.gpu('n', 'nvidia')
        with mock.patch.object(h, 'run', return_value=(0, '12288\n24576\n')) as run:
            text = self.report(True)['AI GPU memory']['detail']
        self.assertIn('8.00 GiB', text)
        self.assertIn('12.00 GiB', text)
        self.assertIn('24.00 GiB', text)
        run.assert_called_once_with('/usr/bin/nvidia-smi', '--query-gpu=memory.total', '--format=csv,noheader,nounits')

    def test_invalid_memory_output(self):
        self.gpu('a', 'amdgpu', 'NaN')
        self.gpu('n', 'nvidia')
        with mock.patch.object(h, 'run', return_value=(0, 'secret invalid\n')):
            r = self.report(True)['AI GPU memory']
        self.assertEqual(r['state'], 'unknown')
        self.assertNotIn('secret', r['detail'])

    def test_no_nvidia_no_command(self):
        self.gpu('i', 'xe')
        with mock.patch.object(h, 'run') as run:
            self.report(True)
        run.assert_not_called()

    def test_accelerator_class(self):
        p = self.sys / 'class/accel/accel0/device'
        p.mkdir(parents=True)
        (p / 'driver').symlink_to('/drivers/amdxdna')
        self.assertIn('amdxdna: 1', self.report()['AI accelerator interfaces']['detail'])

    def test_missing_is_not_proof_of_absence(self):
        r = self.report()
        self.assertEqual(r['AI accelerator interfaces']['state'], 'unknown')
        self.assertIn('does not exclude', r['AI accelerator interfaces']['detail'])

    def test_package_ui_contract(self):
        for path in (REL, REL.parent / 'settings/main.py', REL.parent / 'settings/pages/SystemHealthPage.qml'):
            assert_contract(self, ROOT, path)
        self.assertIn('refreshActiveAIHealth()', (ROOT / 'packaging/iulinux-desktop/rootfs' / REL.parent / 'settings/pages/SystemHealthPage.qml').read_text())
        self.assertIn("len(report['checks']) != 19", (ROOT / 'packaging/iulinux-desktop/rootfs' / REL.parent / 'settings/main.py').read_text())
