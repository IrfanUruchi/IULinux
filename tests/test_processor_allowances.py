import copy
import unittest
from test_rog_beta2_power import status_report, make_policy_report, make_ui, writer, POLICY, detector, domain

class ExperimentalAllowanceTests(unittest.TestCase):
    def assert_ranges(self, status, expected):
        ui=make_ui(status,make_policy_report(status))
        self.assertEqual(ui._processorEffectiveRanges(),expected)
        for key,r in zip(('pl1_w','pl2_w'),expected):
            self.assertEqual(writer['effective_range'](POLICY['session_control']['custom'][key],status['control_ranges'][key]),r)
    def test_no_fixed_ceiling_and_original_presets_fit(self):
        for r in POLICY['session_control']['custom'].values():
            self.assertNotIn('max',r)
            self.assertIs(r['allow_peer_role_limit'],True)
        self.assert_ranges(status_report(),((5,175,1),(5,175,1)))
    def test_higher_detected_peer_not_capped_at_175(self):
        status=status_report(); selected=domain('intel-rapl-mmio',45,90,55);peer=domain('intel-rapl',220,260,55)
        status.update(selected_domain=selected,domains=[selected,peer],control_ranges=detector['derive_control_ranges']([selected,peer],selected))
        self.assert_ranges(status,((5,220,1),(5,260,1)))
    def test_lower_detected_ranges_win(self):
        status=status_report(); selected=domain('intel-rapl-mmio',12,20,25);peer=domain('intel-rapl',20,30,25)
        status.update(selected_domain=selected,domains=[selected,peer],control_ranges=detector['derive_control_ranges']([selected,peer],selected))
        self.assert_ranges(status,((5,25,1),(5,30,1)))
    def test_unknown_firmware_remains_locked(self):
        status=status_report();self.assertIsNone(make_ui(status,make_policy_report(status,'G615LM.999'))._processorEffectiveRanges())
    def test_no_persistence_or_production_permission(self):
        self.assertFalse(POLICY['session_control']['persistence'])
        self.assertFalse(any(POLICY['permissions'].values()))
        self.assertEqual(POLICY['session_control']['recommended'],dict(pl1_w=45,pl2_w=90))
    def test_peer_requires_explicit_opt_in(self):
        p=copy.deepcopy(POLICY['session_control']['custom']['pl1_w']); del p['allow_peer_role_limit']
        with self.assertRaises(ValueError):writer['effective_range'](p,status_report()['control_ranges']['pl1_w'])
        p['allow_peer_role_limit']='true'
        with self.assertRaises(ValueError):writer['effective_range'](p,status_report()['control_ranges']['pl1_w'])
    def test_explicit_bounds_for_other_policies_retained(self):
        p={'min':5,'step':1,'max_source':'detected-role','max':25}
        self.assertEqual(writer['effective_range'](p,status_report()['control_ranges']['pl1_w']),(5,25,1))
    def test_invalid_detected_max_rejected(self):
        p=POLICY['session_control']['custom']['pl1_w'];r=status_report()['control_ranges']['pl1_w']
        for bad in (None,0,-5,float('nan'),True):
            with self.subTest(bad=bad),self.assertRaises(ValueError):writer['effective_range'](p,dict(r,max_w=bad))
