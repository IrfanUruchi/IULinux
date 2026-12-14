import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from contextlib import nullcontext
from test_display_refresh_presets import display, ROOT, REL


from package_source_contract import assert_contract

class TestDisplayPowerProfiles(unittest.TestCase):
    def setUp(self):
        self.low = dict(id='1', width=2560, height=1600, refresh_hz=59.94)
        self.high = dict(id='2', width=2560, height=1600, refresh_hz=239.76)
        self.output = dict(connector='eDP-1', identity='a'*64, output_id='1',
                           refresh_editable=True, current_mode=self.high,
                           refresh_modes=[self.low, self.high])
        self.profile = dict(enabled=True, ac=display.timing(self.high), battery=display.timing(self.low))
        self.key = display.profile_key(self.output)

    def test_transition_debounce_no_initial_write(self):
        t = display.StablePowerTransition()
        self.assertEqual([t.sample(x) for x in ['ac','ac','battery','ac','battery','battery','battery','ac','ac']],
                         [None,None,None,None,None,'battery',None,None,'ac'])

    def test_unknown_resets_baseline(self):
        t = display.StablePowerTransition()
        self.assertEqual([t.sample(x) for x in ['ac','ac','unknown','battery','battery','ac','ac']],
                         [None,None,None,None,None,None,'ac'])

    def test_saved_fractional_timing_and_explicit_enable(self):
        profiles = {}
        display.edit_profile(profiles, self.output, 'ac', self.high)
        with self.assertRaises(ValueError):
            display.edit_profile(profiles, self.output, 'enable', self.high)
        self.output['current_mode'] = self.low
        display.edit_profile(profiles, self.output, 'battery', self.low)
        self.assertFalse(profiles[self.key]['enabled'])
        self.assertEqual(display.edit_profile(profiles, self.output, 'enable', self.low), self.profile)
        display.edit_profile(profiles, self.output, 'battery', self.low)
        self.assertFalse(profiles[self.key]['enabled'])

    def test_stale_save_and_ambiguous_timing(self):
        with self.assertRaises(ValueError):
            display.edit_profile({}, self.output, 'ac', self.low)
        self.output['refresh_modes'].append(dict(self.high, id='3'))
        with self.assertRaises(ValueError):
            display.edit_profile({}, self.output, 'ac', self.high)

    def test_valid_request_and_new_native_ids(self):
        self.assertEqual(display.auto_request(self.output, self.profile, 'battery')['target'], self.low)
        self.output['refresh_modes'][0] = dict(self.low, id='44')
        self.assertEqual(display.auto_request(self.output, self.profile, 'battery')['target']['id'], '44')

    def test_manual_override_disabled_and_missing_mode(self):
        self.output['current_mode'] = dict(self.high, id='5', refresh_hz=120)
        self.assertIsNone(display.auto_request(self.output, self.profile, 'battery'))
        self.output['current_mode'] = self.high
        self.assertIsNone(display.auto_request(self.output, dict(self.profile, enabled=False), 'battery'))
        self.output['refresh_modes'] = [self.high]
        self.assertIsNone(display.auto_request(self.output, self.profile, 'battery'))

    def test_resolution_and_identity(self):
        self.assertNotEqual(display.profile_key(dict(self.output, identity='b'*64)), self.key)
        self.output['refresh_modes'] = [dict(self.low, width=1920), dict(self.high, width=1920)]
        self.assertIsNone(display.auto_request(self.output, self.profile, 'battery'))

    def test_atomic_config_roundtrip_and_malformed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'profiles.json'
            self.assertEqual(display.load_power_profiles(path), {})
            display.write_power_profiles({self.key:self.profile}, path)
            self.assertEqual(display.load_power_profiles(path), {self.key:self.profile})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            path.write_text(json.dumps({'version':1,'profiles':{self.key:dict(self.profile, ac=None)}}))
            with self.assertRaises(ValueError): display.load_power_profiles(path)

    def test_transition_uses_trial_and_reverts_if_source_changes(self):
        calls = []
        def run_trial(request, read, write, decide, emit):
            calls.append(request)
            self.assertEqual(decide(15), 'revert')
            return {'state':'reverted','message':'mock rollback'}
        with mock.patch.object(display, 'session_lock', return_value=nullcontext()), \
             mock.patch.object(display, 'active_session', return_value=True), \
             mock.patch.object(display, 'load_power_profiles', return_value={self.key:self.profile}), \
             mock.patch.object(display, 'native_outputs', return_value=[self.output]), \
             mock.patch.object(display, 'trial', side_effect=run_trial):
            display.automatic_transition('battery', mock.Mock(side_effect=['battery','battery','ac']))
        self.assertEqual(len(calls), 1)

    def test_inactive_session_never_probes_display(self):
        with mock.patch.object(display, 'session_lock', return_value=nullcontext()), \
             mock.patch.object(display, 'active_session', return_value=False), \
             mock.patch.object(display, 'native_outputs') as probe:
            display.automatic_transition('battery', lambda:'battery')
            probe.assert_not_called()

    def test_copies_and_autostart(self):
        for rel in [REL/'iulinux-display-status', REL/'settings/main.py', REL/'settings/pages/DisplayPage.qml',
                    Path('etc/xdg/autostart/iulinux-display-power.desktop')]:
            assert_contract(self, ROOT, rel)
