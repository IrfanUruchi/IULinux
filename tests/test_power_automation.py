import importlib.machinery
import importlib.util
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'overlay/usr/lib/iulinux/iulinux-power-automation'
loader = importlib.machinery.SourceFileLoader('power_automation', str(SCRIPT))
spec = importlib.util.spec_from_loader(loader.name, loader)
power = importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name] = power
loader.exec_module(power)

DEFAULT = json.loads((ROOT / 'packaging/iulinux-desktop/rootfs/etc/iulinux/power-automation.json').read_text())


class FakeController:
    def __init__(self):
        self.applied = []
        self.profile = 'balanced'

    def apply(self, name):
        self.applied.append(name)
        self.profile = name
        return name


class TestPowerAutomation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.power_root = self.root / 'power_supply'
        self.power_root.mkdir()
        self.config_file = self.root / 'config.json'
        self.config = json.loads(json.dumps(DEFAULT))
        self.config['enabled'] = True
        self.write_config()
        self.controller = FakeController()
        self.engine = power.Engine(self.config_file, self.power_root, self.controller)

    def write_config(self):
        self.config_file.write_text(json.dumps(self.config))

    def device(self, name, kind, **fields):
        path = self.power_root / name
        path.mkdir(exist_ok=True)
        (path / 'type').write_text(kind)
        for key, value in fields.items():
            (path / key).write_text(str(value))
        return path

    def test_config_validation_rejects_bad_profiles(self):
        self.config['ac_profile'] = 'ultra-turbo'
        self.write_config()
        with self.assertRaises(power.ConfigError):
            power.load_config(self.config_file)
        self.config['ac_profile'] = 'balanced'
        self.config['poll_interval_seconds'] = True
        self.write_config()
        with self.assertRaises(power.ConfigError):
            power.load_config(self.config_file)

    def test_desktop_does_not_change_profile(self):
        self.assertEqual(self.engine.step(), 'desktop')
        self.assertEqual(self.controller.applied, [])

    def test_initial_ac_then_unplug_then_replug(self):
        battery = self.device('BAT0', 'Battery', present=1, status='Charging', capacity=80)
        supply = self.device('AC', 'Mains', online=1)
        self.config['ac_profile'] = 'performance'
        self.write_config()
        self.assertEqual(self.engine.step(), 'applied')
        self.assertEqual(self.controller.applied, ['performance'])
        (battery / 'status').write_text('Discharging')
        (supply / 'online').write_text('0')
        self.assertEqual(self.engine.step(), 'applied')
        self.assertEqual(self.controller.applied[-1], 'power-saver')
        (battery / 'status').write_text('Charging')
        (supply / 'online').write_text('1')
        self.assertEqual(self.engine.step(), 'applied')
        self.assertEqual(self.controller.applied[-1], 'performance')

    def test_respects_manual_override_until_state_changes(self):
        self.device('BAT0', 'Battery', status='Charging', capacity=70)
        self.device('AC0', 'Mains', online=1)
        self.assertEqual(self.engine.step(), 'applied')
        self.controller.profile = 'performance'
        self.assertEqual(self.engine.step(), 'unchanged')
        self.assertEqual(len(self.controller.applied), 1)

    def test_battery_low_threshold_hysteresis(self):
        battery = self.device('BAT0', 'Battery', status='Discharging', capacity=22)
        self.device('AC0', 'Mains', online=0)
        self.config['battery_profile'] = 'balanced'
        self.write_config()
        self.assertEqual(self.engine.step(), 'applied')
        self.assertEqual(self.controller.applied[-1], 'balanced')
        (battery / 'capacity').write_text('20')
        self.assertEqual(self.engine.step(), 'applied')
        self.assertEqual(self.controller.applied[-1], 'power-saver')
        (battery / 'capacity').write_text('23')
        self.assertEqual(self.engine.step(), 'unchanged')
        (battery / 'capacity').write_text('25')
        self.assertEqual(self.engine.step(), 'applied')
        self.assertEqual(self.controller.applied[-1], 'balanced')

    def test_insufficient_charger_uses_battery(self):
        self.device('BAT0', 'Battery', status='Discharging', capacity=77)
        self.device('USB-C', 'USB_PD', online=1)
        self.assertEqual(power.read_power_state(self.power_root).source, 'battery')

    def test_unknown_status_does_not_change_profile(self):
        self.device('BAT0', 'Battery', status='Unknown', capacity=50)
        self.assertEqual(self.engine.step(), 'unknown')
        self.assertEqual(self.controller.applied, [])

    def test_invalid_policy_suspends_automation(self):
        self.device('BAT0', 'Battery', status='Charging', capacity=70)
        self.device('AC0', 'Mains', online=1)
        self.assertEqual(self.engine.step(), 'applied')
        self.config_file.write_text('{invalid')
        self.assertEqual(self.engine.step(), 'invalid-config')
        self.assertIsNone(self.engine.config)

    def test_disabled_automation_makes_no_changes(self):
        self.device('BAT0', 'Battery', status='Charging', capacity=70)
        self.device('AC0', 'Mains', online=1)
        self.config['enabled'] = False
        self.write_config()
        self.assertEqual(self.engine.step(), 'ac')
        self.assertEqual(self.controller.applied, [])

    def test_config_edit_applies_new_profile(self):
        self.device('BAT0', 'Battery', status='Charging', capacity=90)
        self.device('AC0', 'Mains', online=1)
        self.engine.step()
        self.config['ac_profile'] = 'performance'
        self.write_config()
        self.assertEqual(self.engine.step(), 'applied')
        self.assertEqual(self.controller.applied[-1], 'performance')


class TestProviderOwnership(unittest.TestCase):
    def report(self, overrides, query=False):
        states = {name: ('not-found', 'inactive') for name in
                  ('asusd.service', 'power-profiles-daemon.service',
                   'tuned.service', 'tuned-ppd.service')}
        states.update(overrides)
        # Mock the complete provider snapshot, not the fallback-only query.
        # The result must not depend on host systemd or coordinator state.
        with patch.object(power, 'coordinator_selected', return_value=False), \
             patch.object(power, 'provider_unit_states', return_value=states) as snapshot:
            result = power.provider_report(query=query)
            snapshot.assert_called_once_with()
            return result

    def test_asus_masked_ppd_blocks_generic(self):
        state = self.report({'asusd.service': ('loaded', 'active'),
                             'power-profiles-daemon.service': ('masked', 'inactive')})
        self.assertEqual(state['provider'], 'asus')
        self.assertFalse(state['generic_writes'])

    def test_conflicting_owners_block_generic(self):
        state = self.report({'asusd.service': ('loaded', 'active'),
                             'power-profiles-daemon.service': ('loaded', 'active')})
        self.assertEqual(state['provider'], 'conflict')
        self.assertFalse(state['generic_writes'])

    def test_generic_ppd_owner(self):
        state = self.report({'power-profiles-daemon.service': ('loaded', 'active')})
        self.assertEqual(state['provider'], 'generic')
        self.assertTrue(state['generic_writes'])

    def test_tuned_bridge_owner(self):
        state = self.report({'tuned.service': ('loaded', 'active'),
                             'tuned-ppd.service': ('loaded', 'active')})
        self.assertEqual(state['owner'], 'tuned-ppd')
        self.assertTrue(state['generic_writes'])

    def test_inactive_installed_asus_blocks_generic(self):
        state = self.report({'asusd.service': ('loaded', 'inactive'),
                             'power-profiles-daemon.service': ('loaded', 'active')})
        self.assertFalse(state['generic_writes'])

    def test_no_provider_no_writes(self):
        self.assertFalse(self.report({})['generic_writes'])

    def test_native_names_preserved(self):
        with patch.object(power, 'trusted_asusctl', return_value='/usr/bin/asusctl'):
            provider = power.AsusReadProvider()
        with patch.object(provider, '_run', side_effect=[
                'Quiet\nBalanced\nPerformance',
                'Active profile: Quiet\n\nAC profile Performance\nBattery profile Quiet']):
            report = provider.report()
        self.assertEqual(report['current_profile'], 'Quiet')
        self.assertEqual(report['native_ac_profile'], 'Performance')
        self.assertEqual(report['native_battery_profile'], 'Quiet')

    def test_manual_generic_write_blocked_before_cli(self):
        with patch.object(power, 'coordinator_selected', return_value=False), \
             patch.object(power, 'provider_report', return_value={
                'generic_writes': False, 'reason': 'ASUS owns profiles'}), \
             patch.object(power.ProfileCtl, '_run') as run:
            with self.assertRaisesRegex(RuntimeError, 'ASUS owns profiles'):
                power.GenericOwnedController().apply('power-saver')
            run.assert_not_called()



class TestAsusNativePresets(unittest.TestCase):
    """Native writes are user-session-only and never use the generic controller."""

    def setUp(self):
        self.owner = {'provider': 'asus', 'owner': 'asusd', 'reason': ''}
        self.env = [
            patch.object(power, 'coordinator_selected', return_value=False),
            patch.object(power.os, 'geteuid', return_value=1000),
            patch.object(power, 'trusted_asusctl', return_value='/usr/bin/asusctl'),
            patch.object(power, 'provider_report', return_value=self.owner),
            patch.object(power, 'load_config', return_value={'enabled': False}),
            patch.object(power, 'unit_state', return_value=('loaded', 'inactive')),
        ]
        for context in self.env:
            context.start()
            self.addCleanup(context.stop)
        self.controller = power.AsusReadProvider()
        self.presets = {'-a': 'Performance', '-b': 'Quiet'}
        self.writes = []

    def report(self):
        return {'profiles': ['Quiet', 'Balanced', 'Performance'],
                'current_profile': 'Quiet',
                'native_ac_profile': self.presets['-a'],
                'native_battery_profile': self.presets['-b']}

    def cli_run(self, *args):
        self.assertEqual(args[:2], ('profile', 'set'))
        self.writes.append(args)
        self.presets[args[2]] = args[3]
        return ''

    def test_successful_ac_and_battery_preset_write(self):
        with patch.object(self.controller, 'report', side_effect=self.report), \
             patch.object(self.controller, '_run', side_effect=self.cli_run):
            result = self.controller.set_presets('Quiet', 'Balanced')
        self.assertEqual(result['native_ac_profile'], 'Quiet')
        self.assertEqual(result['native_battery_profile'], 'Balanced')
        self.assertEqual(self.writes, [('profile', 'set', '-a', 'Quiet'),
                                       ('profile', 'set', '-b', 'Balanced')])

    def test_existing_preset_is_not_rewritten(self):
        with patch.object(self.controller, 'report', side_effect=self.report), \
             patch.object(self.controller, '_run', side_effect=self.cli_run):
            self.controller.set_presets('Performance', 'Balanced')
        self.assertEqual(self.writes, [('profile', 'set', '-b', 'Balanced')])

    def test_failure_attempts_rollback_of_both_sources(self):
        def fail_battery(*args):
            self.cli_run(*args)
            if args == ('profile', 'set', '-b', 'Balanced'):
                raise RuntimeError('Native authorization denied after write')
            return ''
        with patch.object(self.controller, 'report', side_effect=self.report), \
             patch.object(self.controller, '_run', side_effect=fail_battery):
            with self.assertRaisesRegex(RuntimeError, 'presets restored'):
                self.controller.set_presets('Quiet', 'Balanced')
        self.assertEqual(self.presets, {'-a': 'Performance', '-b': 'Quiet'})

    def test_invalid_profile_never_writes(self):
        with patch.object(self.controller, 'report', side_effect=self.report), \
             patch.object(self.controller, '_run', side_effect=self.cli_run):
            with self.assertRaisesRegex(RuntimeError, 'not reported'):
                self.controller.set_presets('Turbo', 'Quiet')
        self.assertEqual(self.writes, [])

    def test_generic_policy_must_be_disabled(self):
        with patch.object(power, 'load_config', return_value={'enabled': True}), \
             patch.object(self.controller, '_run', side_effect=self.cli_run):
            with self.assertRaisesRegex(RuntimeError, 'Disable the saved generic'):
                self.controller.set_presets('Quiet', 'Balanced')
        self.assertEqual(self.writes, [])

    def test_generic_service_must_be_stopped(self):
        with patch.object(power, 'unit_state', return_value=('loaded', 'active')), \
             patch.object(self.controller, '_run', side_effect=self.cli_run):
            with self.assertRaisesRegex(RuntimeError, 'Stop IULinux generic'):
                self.controller.set_presets('Quiet', 'Balanced')
        self.assertEqual(self.writes, [])

    def test_ownership_conflict_never_writes(self):
        with patch.object(power, 'provider_report', return_value={'provider': 'conflict', 'owner': 'unknown', 'reason': 'overlap'}), \
             patch.object(self.controller, '_run', side_effect=self.cli_run):
            with self.assertRaisesRegex(RuntimeError, 'overlap'):
                self.controller.set_presets('Quiet', 'Balanced')
        self.assertEqual(self.writes, [])

    def test_root_must_not_execute_native_cli(self):
        with patch.object(power.os, 'geteuid', return_value=0), \
             patch.object(self.controller, '_run', side_effect=self.cli_run):
            with self.assertRaisesRegex(RuntimeError, 'desktop user'):
                self.controller.set_presets('Quiet', 'Balanced')
        self.assertEqual(self.writes, [])


if __name__ == '__main__':
    unittest.main()
