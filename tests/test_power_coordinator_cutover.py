"""Cutover and client tests; no real bus, units, profile changes or system files."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
LIB = 'usr/lib/iulinux/'
OVERLAY = ROOT / 'overlay'
DESKTOP = ROOT / 'packaging/iulinux-desktop/rootfs'
SYSTEM = ROOT / 'packaging/iulinux-system/rootfs'
sys.path.insert(0, str(SYSTEM / LIB / 'power_coordinator'))
from client import Client, Uncertain


def load(name, filename):
    loader = importlib.machinery.SourceFileLoader(name, str(OVERLAY / LIB / filename))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    loader.exec_module(module)
    return module


power = load('cutover_power', 'iulinux-power-automation')
config = load('cutover_config', 'iulinux-power-automation-configure')


class TestCutover(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.marker = Path(tmp.name) / 'marker'
        for module in (power, config):
            patcher = patch.object(module, 'COORDINATOR_MARKER', self.marker)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_absent_preserves_legacy(self):
        power.require_legacy_write()
        config.require_legacy_write()

    def test_marker_blocks_all_legacy_entry_points(self):
        self.marker.touch()
        with patch.object(power.subprocess, 'run') as run, patch.object(power, 'unit_state') as units:
            self.assertFalse(power.provider_report()['generic_writes'])
            self.assertFalse(power.provider_report()['native_cli_available'])
            self.assertEqual(power.provider_report()['provider'], 'coordinator')
            with self.assertRaises(RuntimeError): power.ProfileCtl().apply('balanced')
            with self.assertRaises(RuntimeError): power.GenericOwnedController().apply('balanced')
            with self.assertRaises(RuntimeError): power.ProfileCtl()._run('set', 'balanced')
            with self.assertRaises(RuntimeError): power.ProfileCtl()._run('profile', 'set', '-a', 'Quiet')
            asus = object.__new__(power.AsusReadProvider)
            with self.assertRaises(RuntimeError): asus.set_presets('Quiet', 'Performance')
            run.assert_not_called()
            units.assert_not_called()

    def test_dangling_marker_blocks(self):
        self.marker.symlink_to('missing')
        self.assertTrue(power.coordinator_selected())
        self.assertTrue(config.coordinator_selected())

    def test_marker_access_error_blocks(self):
        with patch.object(Path, 'lstat', side_effect=PermissionError):
            self.assertTrue(power.coordinator_selected())
            self.assertTrue(config.coordinator_selected())

    def test_config_enable_blocked_before_write(self):
        self.marker.touch()
        path = self.marker.parent / 'policy.json'
        data = json.loads((DESKTOP/'etc/iulinux/power-automation.json').read_text())
        path.write_text(json.dumps(data))
        original = path.read_bytes()
        data['enabled'] = True
        service = Mock()
        with self.assertRaises(RuntimeError):
            config.configure(json.dumps(data), path=path, validator=power.validate_config_data, service_action_fn=service)
        self.assertEqual(path.read_bytes(), original)
        service.assert_not_called()
        with patch.object(config.subprocess, 'run') as run:
            with self.assertRaises(RuntimeError): config.service_action(True)
            run.assert_not_called()

    def test_package_copies_and_no_activation(self):
        for rel in (LIB+'iulinux-power-automation', LIB+'iulinux-power-automation-configure',
                    'usr/lib/systemd/system/iulinux-power-automation.service'):
            self.assertEqual((OVERLAY/rel).read_bytes(), (DESKTOP/rel).read_bytes())
        self.assertIn('ConditionPathExists=!/etc/iulinux/power-coordinator.enabled',
                      (DESKTOP/'usr/lib/systemd/system/iulinux-power-automation.service').read_text())
        self.assertFalse((SYSTEM/'etc/iulinux/power-coordinator.enabled').exists())
        self.assertIn('ConditionPathExists=/etc/iulinux/power-coordinator.enabled',
                      (SYSTEM/'usr/lib/systemd/system/iulinux-power-coordinator.service').read_text())


class TestClient(unittest.TestCase):
    def setUp(self):
        self.bus = Mock()
        self.bus.get_name_owner.return_value = ':1.7'
        self.bus.get_unix_user.return_value = 0
        self.client = Client(self.bus, sleep=lambda _:None)
        self.before = dict(generation=7, phase='Idle')
        self.pending = dict(generation=8, phase='Pending', requested='performance')
        self.applied = dict(generation=8, phase='Applied', requested='performance', native='performance', platform='performance', owner=':1.8')

    def test_verified_request_once(self):
        self.bus.call_blocking.side_effect = [self.before,8,self.pending,self.applied]
        self.assertEqual(self.client.request('performance'),self.applied)
        calls = self.bus.call_blocking.call_args_list
        self.assertEqual([c.args[3] for c in calls], ['GetState','RequestProfile','GetState','GetState'])
        self.assertTrue(all(c.args[0] == ':1.7' for c in calls))
        self.assertEqual(calls[1].args[5], ('performance',7))

    def test_no_retry_on_lost_reply(self):
        self.bus.call_blocking.side_effect = [self.before, TimeoutError()]
        with self.assertRaises(Uncertain): self.client.request('performance')
        self.assertEqual(self.bus.call_blocking.call_count,2)

    def test_wrong_generation_or_uncertain_or_incomplete(self):
        for state in (dict(self.applied,generation=9), dict(self.applied,phase='Uncertain'),dict(self.applied,native='balanced')):
            with self.subTest(state=state):
                self.bus.call_blocking.reset_mock()
                self.bus.call_blocking.side_effect = [self.before,8,state]
                with self.assertRaises(Uncertain): self.client.request('performance')
                self.assertEqual(self.bus.call_blocking.call_count,3)

    def test_owner_change_blocks(self):
        self.bus.get_name_owner.side_effect = [':1.7',':1.7',':1.8']
        self.bus.call_blocking.return_value = self.before
        with self.assertRaises(Uncertain): self.client.request('performance')
        self.assertEqual(self.bus.call_blocking.call_count,1)

    def test_nonroot_owner_blocks(self):
        self.bus.get_unix_user.return_value = 1000
        with self.assertRaises(Uncertain): self.client.request('performance')
        self.bus.call_blocking.assert_not_called()

    def test_busy_state_does_not_submit(self):
        self.bus.call_blocking.return_value = self.pending
        with self.assertRaises(Uncertain): self.client.request('performance')
        self.assertEqual(self.bus.call_blocking.call_count,1)

    def test_invalid_input_never_contacts_bus(self):
        with self.assertRaises(ValueError): self.client.request('../../profile')
        self.bus.get_name_owner.assert_not_called()

    def test_deadline_does_not_replay(self):
        t = [0]
        self.client = Client(self.bus, clock=lambda:t[0], sleep=lambda v:t.__setitem__(0,t[0]+v))
        self.bus.call_blocking.side_effect = [self.before,8]+[self.pending]*20
        with self.assertRaises(Uncertain): self.client.request('performance',timeout=.5)
        self.assertEqual(sum(c.args[3]=='RequestProfile' for c in self.bus.call_blocking.call_args_list),1)
