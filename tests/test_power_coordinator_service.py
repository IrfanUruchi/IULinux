"""Generic direct backend and service packaging: no real bus or hardware writes."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = ROOT / 'packaging/iulinux-system/rootfs'
LIB = SYSTEM / 'usr/lib/iulinux/power_coordinator'
sys.path.insert(0, str(LIB))
from direct_backend import DirectBackend, machine_identity
from coordinator import Coordinator, Journal
from native_adapters import UNITS, ASUS, PPD


class TestDirectBackend(unittest.TestCase):
    def setUp(self):
        self.config = {'identity': 'a'*64, 'choices': ['balanced', 'performance']}
        self.transport = Mock()
        self.transport.owners.return_value = {}
        self.unit = Mock(return_value=('masked', 'inactive'))
        self.current = 'balanced'
        self.choices = frozenset(self.config['choices'])
        self.identity = Mock(return_value='a'*64)
        self.writer = Mock(side_effect=self.write)
        self.backend = DirectBackend(self.transport, config=lambda:self.config,
            identity=self.identity, units=self.unit,
            kernel=lambda:(self.current,self.choices), writer=self.writer)

    def write(self, profile):
        self.current = profile

    def test_valid_request_readback(self):
        with tempfile.TemporaryDirectory() as d:
            journal = Journal(Path(d)/'state')
            self.addCleanup(journal.close)
            c = Coordinator(journal,self.backend)
            g = c.request('performance',0)
            self.assertEqual(c.process(g).phase,'Applied')
            self.writer.assert_called_once_with('performance')
            self.current = 'balanced'
            self.assertEqual(c.reconcile().phase,'Uncertain')
            self.writer.assert_called_once()

    def test_inactive_unmasked_competitor_blocks(self):
        for offender in UNITS:
            self.unit.side_effect = lambda unit: ('loaded','inactive') if unit==offender else ('masked','inactive')
            with self.assertRaises(RuntimeError): self.backend.snapshot()
        self.writer.assert_not_called()

    def test_bus_owner_blocks(self):
        for name in (ASUS, PPD):
            self.transport.owners.return_value = {name:':1.2'}
            with self.assertRaises(RuntimeError): self.backend.snapshot()
        self.writer.assert_not_called()

    def test_firmware_identity_change_blocks(self):
        self.identity.return_value = 'b'*64
        with self.assertRaises(RuntimeError): self.backend.snapshot()
        self.writer.assert_not_called()

    def test_kernel_choice_change_blocks(self):
        self.choices = frozenset(('balanced','performance','quiet'))
        with self.assertRaises(RuntimeError): self.backend.snapshot()
        self.writer.assert_not_called()

    def test_custom_current_blocks(self):
        self.current = 'custom'
        with self.assertRaises(RuntimeError): self.backend.snapshot()
        self.writer.assert_not_called()

    def test_stale_owner_or_unsupported_profile_blocks(self):
        owner = self.backend.snapshot().owner
        for profile, token in [('performance','old'),('quiet',owner)]:
            with self.assertRaises(RuntimeError): self.backend.apply(profile,token)
        self.writer.assert_not_called()

    def test_noop_does_not_write(self):
        self.backend.apply('balanced',self.backend.snapshot().owner)
        self.writer.assert_not_called()

    def test_ownership_change_during_discovery(self):
        self.transport.owners.side_effect = [{},{PPD:':1.8'}]
        with self.assertRaises(RuntimeError): self.backend.snapshot()
        self.writer.assert_not_called()

    def test_identity_bound_to_local_machine_and_rejects_asus(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            for key,val in {'sys_vendor':'Generic','product_name':'Laptop','board_name':'Board','bios_version':'1'}.items():
                (d/key).write_text(val)
            local=d/'machine-id'
            local.write_text('a'*32)
            before=machine_identity(d,local)
            local.write_text('b'*32)
            self.assertNotEqual(before,machine_identity(d,local))
            (d/'sys_vendor').write_text('ASUSTeK COMPUTER INC.')
            with self.assertRaises(RuntimeError): machine_identity(d,local)

    def test_packaging_opt_in_and_root_auth(self):
        unit=(SYSTEM/'usr/lib/systemd/system/iulinux-power-coordinator.service').read_text()
        self.assertIn('ConditionPathExists=/etc/iulinux/power-coordinator.enabled',unit)
        self.assertIn('ReadOnlyPaths=/sys',unit)
        self.assertIn('ReadWritePaths=/sys/firmware/acpi/platform_profile',unit)
        self.assertFalse((SYSTEM/'etc/iulinux/power-coordinator.enabled').exists())
        self.assertFalse((SYSTEM/'usr/share/dbus-1/system-services/org.iulinux.PowerCoordinator1.service').exists())
        policy=ET.parse(SYSTEM/'usr/share/polkit-1/actions/com.iulinux.power-coordinator.policy')
        self.assertEqual(policy.findtext('.//allow_active'),'auth_admin')
        self.assertEqual(policy.findtext('.//allow_any'),'no')
        self.assertIn('require_root(sender)',(LIB/'dbus_api.py').read_text())
        ET.parse(SYSTEM/'usr/share/dbus-1/system.d/org.iulinux.PowerCoordinator1.conf')
        self.assertTrue((SYSTEM/'usr/lib/iulinux/iulinux-coordinator-request').stat().st_mode & 0o100)
        for rel in ('usr/lib/systemd/system/iulinux-power-coordinator.service','usr/lib/iulinux/iulinux-coordinator-request'):
            self.assertFalse((ROOT/'overlay'/rel).exists())
            self.assertFalse((ROOT/'packaging/iulinux-desktop/rootfs'/rel).exists())
