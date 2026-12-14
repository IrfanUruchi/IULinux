"""Offline fixtures for batched ownership and disabled daemon sampling."""
import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/iulinux-power-automation'
loader = importlib.machinery.SourceFileLoader('power_provider_batch_fixture', str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
power = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = power
loader.exec_module(power)


def states():
    return {u: ('not-found', 'inactive') for u in power.PROVIDER_UNITS} | {
        'power-profiles-daemon.service': ('loaded', 'active')}


def output(rows):
    return '\n\n'.join(f'Id={u}\nLoadState={s[0]}\nActiveState={s[1]}'
                       for u, s in rows.items()) + '\n'


class ProviderBatchTests(unittest.TestCase):
    def test_complete_batch(self):
        with patch.object(power.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, output(states()), '')) as run, patch.object(power, 'unit_state') as single:
            self.assertEqual(power.provider_unit_states(), states())
            run.assert_called_once()
            single.assert_not_called()

    def test_bad_batches_use_fresh_individual_checks(self):
        good = output(states())
        for rc, data in [(1, good), (0, ''), (0, good + '\n' + good),
                         (0, good.replace('Id=asusd.service', 'Id=alias.service')),
                         (0, good.replace('LoadState=loaded', 'LoadState=')),
                         (0, good.replace('ActiveState=active', ''))]:
            with self.subTest(rc=rc, data=data), patch.object(power.subprocess, 'run', return_value=subprocess.CompletedProcess([], rc, data, '')), patch.object(power, 'unit_state', side_effect=states().__getitem__) as single:
                self.assertEqual(power.provider_unit_states(), states())
                self.assertEqual(single.call_count, 4)

    def test_timeout_fallback(self):
        with patch.object(power.subprocess, 'run', side_effect=subprocess.TimeoutExpired('systemctl', 2)), patch.object(power, 'unit_state', side_effect=states().__getitem__):
            self.assertEqual(power.provider_unit_states(), states())

    def test_fallback_failure_blocks_writes(self):
        with patch.object(power, 'coordinator_selected', return_value=False), patch.object(power.subprocess, 'run', side_effect=OSError('unavailable')), patch.object(power, 'unit_state', side_effect=RuntimeError('ownership unknown')):
            self.assertFalse(power.provider_report(query=False)['generic_writes'])

    def test_conflict_and_fresh_write_gate(self):
        conflict = states() | {'asusd.service': ('loaded', 'active')}
        with patch.object(power, 'coordinator_selected', return_value=False), patch.object(power, 'provider_unit_states', side_effect=[states(), conflict]) as probe, patch.object(power.ProfileCtl, 'apply') as write:
            self.assertTrue(power.provider_report(query=False)['generic_writes'])
            with self.assertRaises(RuntimeError):
                power.GenericOwnedController().apply('balanced')
            self.assertEqual(probe.call_count, 2)
            write.assert_not_called()

    def test_coordinator_marker_blocks_before_query(self):
        with patch.object(power, 'coordinator_selected', return_value=True), patch.object(power, 'provider_unit_states') as query:
            self.assertFalse(power.provider_report(query=False)['generic_writes'])
            query.assert_not_called()

    def test_disabled_daemon_skips_hardware_and_recovers(self):
        config = {'enabled': False, 'ac_profile': 'balanced'}
        controller = Mock()
        engine = power.Engine(controller=controller)
        with patch.object(power, 'load_config', side_effect=[config, {**config, 'enabled': True}]), patch.object(power, 'read_power_state', return_value=power.PowerSnapshot('ac', None, 'fixture')) as read:
            self.assertEqual(engine.step(skip_disabled_probe=True), 'disabled')
            read.assert_not_called()
            controller.apply.assert_not_called()
            self.assertEqual(engine.step(skip_disabled_probe=True), 'applied')
            read.assert_called_once()
            controller.apply.assert_called_once_with('balanced')

    def test_one_shot_preserves_disabled_source_result(self):
        engine = power.Engine(controller=Mock())
        with patch.object(power, 'load_config', return_value={'enabled': False}), patch.object(power, 'read_power_state', return_value=power.PowerSnapshot('battery', 50, 'fixture')):
            self.assertEqual(engine.step(), 'battery')
            engine.controller.apply.assert_not_called()


if __name__ == '__main__':
    unittest.main()
