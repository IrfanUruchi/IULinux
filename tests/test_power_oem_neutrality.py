"""Offline provider arbitration fixtures; no hardware or services accessed."""
import importlib.machinery
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/iulinux-power-automation'
loader = importlib.machinery.SourceFileLoader('power_oem_neutral_fixture', str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
power = importlib.util.module_from_spec(spec)
sys.modules[loader.name] = power
loader.exec_module(power)


def snapshot(*active):
    return {u: ('loaded', 'active') if u in active else ('not-found', 'inactive')
            for u in power.PROVIDER_UNITS}


class NeutralProviderTests(unittest.TestCase):
    def test_generic_ppd_needs_no_oem_adapter(self):
        self.assertEqual(power.select_provider(snapshot('power-profiles-daemon.service')),
                         ('generic', 'power-profiles-daemon', ''))

    def test_tuned_bridge_needs_no_oem_adapter(self):
        self.assertEqual(power.select_provider(snapshot('tuned.service', 'tuned-ppd.service')),
                         ('generic', 'tuned-ppd', ''))

    def test_native_adapter_is_optional(self):
        self.assertEqual(power.select_provider(snapshot('asusd.service')), ('asus', 'asusd', ''))

    def test_every_competitor_uses_same_exclusion_rule(self):
        for provider, owner, units in power.PROVIDER_GROUPS:
            for competitor in set(power.PROVIDER_UNITS) - set(units):
                for state in [('loaded', 'inactive'), ('loaded', 'failed'),
                              ('loaded', 'active'), ('loaded', 'activating'),
                              ('error', 'inactive'), ('unknown', 'unknown'),
                              ('masked', 'active')]:
                    with self.subTest(owner=owner, competitor=competitor, state=state):
                        self.assertEqual(power.select_provider(snapshot(*units) | {competitor: state})[0], 'conflict')

    def test_masked_and_missing_competitors_allowed(self):
        for provider, owner, units in power.PROVIDER_GROUPS:
            for state in [('masked', 'inactive'), ('masked', 'failed'),
                          ('not-found', 'inactive'), ('not-found', 'failed')]:
                with self.subTest(owner=owner, state=state):
                    rows = {u: ('loaded', 'active') if u in units else state for u in power.PROVIDER_UNITS}
                    self.assertEqual(power.select_provider(rows), (provider, owner, ''))

    def test_tuned_requires_both_services(self):
        for unit in ('tuned.service', 'tuned-ppd.service'):
            self.assertEqual(power.select_provider(snapshot(unit))[0], 'unsupported')

    def test_transition_or_invalid_active_service_not_authorized(self):
        for state in [('loaded', 'activating'), ('loaded', 'deactivating'), ('masked', 'active'), ('error', 'active')]:
            self.assertEqual(power.select_provider(snapshot() | {'asusd.service': state})[0], 'unsupported')

    def test_no_provider(self):
        self.assertEqual(power.select_provider(snapshot())[0], 'unsupported')

    def test_incomplete_snapshot(self):
        with self.assertRaises(RuntimeError):
            power.select_provider({})

    def test_generic_report_never_probes_asus(self):
        with patch.object(power, 'coordinator_selected', return_value=False), patch.object(power, 'provider_unit_states', return_value=snapshot('power-profiles-daemon.service')), patch.object(power, 'AsusReadProvider') as asus, patch.object(power, 'ProfileCtl') as generic:
            generic.return_value.available.return_value = {'balanced'}
            generic.return_value.current.return_value = 'balanced'
            self.assertTrue(power.provider_report()['generic_writes'])
            asus.assert_not_called()

    def test_conflict_never_probes_provider_or_writes(self):
        rows = snapshot('power-profiles-daemon.service') | {'tuned.service': ('loaded', 'inactive')}
        with patch.object(power, 'coordinator_selected', return_value=False), patch.object(power, 'provider_unit_states', return_value=rows), patch.object(power, 'AsusReadProvider') as asus, patch.object(power.ProfileCtl, 'apply') as write:
            self.assertFalse(power.provider_report()['generic_writes'])
            with self.assertRaises(RuntimeError):
                power.GenericOwnedController().apply('balanced')
            asus.assert_not_called()
            write.assert_not_called()

    def test_coordinator_exclusive(self):
        with patch.object(power, 'coordinator_selected', return_value=True), patch.object(power, 'provider_unit_states') as query:
            self.assertEqual(power.provider_report()['provider'], 'coordinator')
            query.assert_not_called()


if __name__ == '__main__':
    unittest.main()
