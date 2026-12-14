"""Staged adapters: fake bus, unit status, and kernel readback only."""
import sys
import re
import subprocess
from pathlib import Path
import unittest
from unittest.mock import Mock
from dataclasses import replace

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / 'packaging/iulinux-system/rootfs/usr/lib/iulinux/power_coordinator'
sys.path.insert(0, str(PAYLOAD))
from native_adapters import (Authority, NativeBackend, DBusTransport, PPD, LEGACY, ASUS, TUNED, UNITS)


class TestNativeAdapters(unittest.TestCase):
    def setUp(self):
        self.bus = Mock()
        self.bus.owners.return_value = {PPD: ':1.7', LEGACY: ':1.7'}
        self.states = {u: ('not-found','inactive') for u in UNITS}
        self.states[UNITS[1]] = ('loaded','active')
        self.grant = Authority('ppd', {'balanced':'balanced','power-saver':'low-power','performance':'performance'})
        self.properties = {'ActiveProfile':'balanced', 'Profiles':[{'Profile':v} for v in self.grant.mapping]}
        self.bus.get.side_effect = lambda endpoint, prop: self.properties[prop]
        self.kernel = Mock(return_value=('balanced', frozenset(self.grant.mapping.values())))
        self.backend = NativeBackend(self.bus, lambda:self.grant, self.states.__getitem__, self.kernel)

    def test_default_denies(self):
        backend = NativeBackend(self.bus, units=self.states.__getitem__, kernel=self.kernel)
        with self.assertRaises(RuntimeError): backend.apply('performance', ':1.7')
        self.bus.set.assert_not_called()

    def test_ppd_targets_unique_name(self):
        snap = self.backend.snapshot()
        self.assertTrue(snap.exclusive)
        self.backend.apply('performance', snap.owner)
        endpoint, value = self.bus.set.call_args.args
        self.assertEqual((endpoint.owner, endpoint.path, endpoint.interface, value), (':1.7','/org/freedesktop/UPower/PowerProfiles',PPD,'performance'))

    def test_legacy_alias(self):
        self.bus.owners.return_value = {LEGACY: ':1.9'}
        self.backend.apply('power-saver', ':1.9')
        endpoint, value = self.bus.set.call_args.args
        self.assertEqual((endpoint.path, endpoint.interface, value), ('/net/hadess/PowerProfiles', LEGACY,'power-saver'))

    def test_conflicting_aliases(self):
        self.bus.owners.return_value = {PPD: ':1.7', LEGACY: ':1.8'}
        with self.assertRaises(RuntimeError): self.backend.apply('performance', ':1.7')
        self.bus.set.assert_not_called()

    def test_unmasked_inactive_competitor(self):
        self.states[UNITS[0]] = ('loaded','inactive')
        with self.assertRaises(RuntimeError): self.backend.snapshot()
        self.bus.set.assert_not_called()

    def test_legacy_writer_blocks(self):
        self.states[UNITS[4]] = ('loaded','active')
        with self.assertRaises(RuntimeError): self.backend.snapshot()

    def test_kernel_mismatch_and_unknown_target(self):
        self.kernel.return_value = ('performance',frozenset(self.grant.mapping.values()))
        with self.assertRaises(RuntimeError): self.backend.apply('performance', ':1.7')
        self.kernel.return_value = ('balanced',frozenset({'balanced'}))
        with self.assertRaises(RuntimeError): self.backend.apply('performance', ':1.7')
        self.bus.set.assert_not_called()

    def test_owner_changes_before_write(self):
        self.bus.owners.side_effect = [{PPD:':1.7'}, {PPD:':1.8'}]
        with self.assertRaises(RuntimeError): self.backend.apply('performance', ':1.7')
        self.bus.set.assert_not_called()

    def test_tuned_bridge_includes_underlying_owner(self):
        self.states[UNITS[1]] = ('masked','inactive')
        self.states[UNITS[2]] = self.states[UNITS[3]] = ('loaded','active')
        self.grant = replace(self.grant,provider='tuned-ppd')
        self.bus.owners.return_value = {PPD:':1.7', TUNED:':1.8'}
        snap = self.backend.snapshot()
        self.assertEqual(snap.owner, ':1.7+:1.8')
        self.bus.owners.return_value = {PPD:':1.7', TUNED:':1.9'}
        with self.assertRaises(RuntimeError): self.backend.apply('performance', snap.owner)
        self.bus.set.assert_not_called()

    def test_asus_validated_mapping_and_native_id(self):
        self.states[UNITS[1]] = ('masked','inactive')
        self.states[UNITS[0]] = ('loaded','active')
        self.bus.owners.return_value = {ASUS:':1.4'}
        self.grant = Authority('asus',{'Quiet':'quiet','Performance':'performance'},'/xyz/ljones/Platform')
        self.properties = {'PlatformProfile':2,'PlatformProfileChoices':[1,2]}
        self.kernel.return_value = ('quiet',frozenset({'quiet','performance'}))
        snap = self.backend.snapshot()
        self.assertEqual(snap.native,'Quiet')
        self.backend.apply('Performance',snap.owner)
        endpoint, value = self.bus.set.call_args.args
        self.assertEqual((endpoint.owner, endpoint.path, endpoint.property, value), (':1.4','/xyz/ljones/Platform','PlatformProfile',1))

    def test_no_bus_activation_in_transport(self):
        bus = Mock()
        bus.list_names.return_value = [PPD]
        bus.get_name_owner.return_value = ':1.4'
        transport = DBusTransport(bus)
        self.assertEqual(transport.owners(), {PPD:':1.4'})
        bus.get_name_owner.assert_called_once_with(PPD)
        bus.get_object.assert_not_called()

    def test_packaged_once_not_activated(self):
        self.assertTrue((PAYLOAD/'coordinator.py').is_file())
        self.assertTrue((PAYLOAD/'dbus_api.py').is_file())
        self.assertFalse((ROOT/'src/power_coordinator/coordinator.py').exists())
        rootfs = ROOT/'packaging/iulinux-system/rootfs'
        self.assertIn('ConditionPathExists=/etc/iulinux/power-coordinator.enabled',
                      (rootfs/'usr/lib/systemd/system/iulinux-power-coordinator.service').read_text())
        control = (ROOT/'packaging/iulinux-system/DEBIAN/control').read_text()
        # These are compatibility floors, not exact release revisions.
        version = re.search(r'^Version: (\S+)$', control, re.MULTILINE)
        self.assertIsNotNone(version, 'Missing package version')
        depends = re.search(r'^Depends: (.+(?:\n[ \t].+)*)', control, re.MULTILINE)
        self.assertIsNotNone(depends, 'Missing package dependencies')
        desktop = re.search(r'(?:^|,)\s*iulinux-desktop\s*\(>=\s*([^\s)]+)\)\s*(?=,|$)',
                            depends.group(1))
        self.assertIsNotNone(desktop, 'Missing mandatory desktop compatibility floor')
        for actual, minimum in ((version.group(1), '0.1~alpha1-37'),
                                (desktop.group(1), '0.1~alpha1-27')):
            self.assertEqual(subprocess.run(
                ['dpkg', '--compare-versions', actual, 'ge', minimum],
                check=False).returncode, 0, f'{actual} must be >= {minimum}')
