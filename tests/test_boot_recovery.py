"""Boot recovery fixture tests: no APT, EFI or real boot changes."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = ROOT/'packaging/iulinux-system/rootfs'
HELPER = SYSTEM/'usr/lib/iulinux/iulinux-boot-recovery'
loader = importlib.machinery.SourceFileLoader('boot_recovery', str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
b = importlib.util.module_from_spec(spec)
loader.exec_module(b)


class TestBootRecovery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.store = b.Store(self.root/'state', os.geteuid(), anchor=self.root)
        self.release = '7.0.0-43-generic'
        self.boot_id = '12345678-1234-1234-1234-123456789abc'
        self.report = {'schema': 1, 'result': 'artifacts-observed', 'bootability_verified': False,
                       'checks': [{'check': 'fallback-candidates', 'status': 'attention'}],
                       'kernels': [{'release': self.release, 'running': True, 'artifacts_observed': True}]}
        for rel in ('boot/vmlinuz-'+self.release, 'boot/initrd.img-'+self.release,
                    'lib/modules/'+self.release+'/modules.dep'):
            p = self.root/rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b'fixture')

    def test_pending_persists(self):
        with self.store.locked():
            state = self.store.load(); b.mark_pending(state, 100); self.store.save(state)
        with self.store.locked():
            obs = self.store.load()['observation']
            self.assertEqual(obs['phase'], 'pending')
            self.assertFalse(obs['transaction_success_verified'])
            self.assertEqual((self.store.directory/'state.json').stat().st_mode & 0o777, 0o600)

    def test_post_not_transaction_success(self):
        with self.store.locked():
            state = self.store.load(); b.observe(state, self.report, 101, 'post-update')
            self.assertEqual(state['observation']['phase'], 'observed')
            self.assertFalse(state['observation']['transaction_success_verified'])
            self.assertEqual(state['boot_records'], [])

    def test_unavailable_not_healthy(self):
        with self.store.locked():
            state = self.store.load(); b.mark_pending(state, 100); b.observe(state, None, 101, 'post-update')
            self.assertEqual(state['observation']['phase'], 'unavailable')
            self.assertIsNone(state['observation']['report'])

    def test_record_and_duplicate(self):
        with self.store.locked():
            state = self.store.load()
            r = b.record_boot(state, self.report, self.root, self.release, self.boot_id, 102)
            self.assertTrue(r['administrator_confirmed_running_boot'])
            self.assertFalse(r['bootability_verified'])
            self.assertEqual(len(r['artifact_sha256_at_confirmation']['kernel']), 64)
            self.store.save(state)
            with self.assertRaises(ValueError):
                b.record_boot(state, self.report, self.root, self.release, self.boot_id, 103)

    def test_bad_current_or_unresolved_checks(self):
        state = {'boot_records': []}
        with self.assertRaises(ValueError): b.record_boot(state, None, self.root, self.release, self.boot_id, 1)
        self.report['checks'].append({'check':'efi-shim','status':'unknown'})
        with self.assertRaises(ValueError): b.record_boot(state, self.report, self.root, self.release, self.boot_id, 1)
        self.assertEqual(state['boot_records'], [])

    def test_symlink_artifact_rejected(self):
        p = self.root/'boot'/('vmlinuz-'+self.release)
        p.unlink(); p.symlink_to(self.root/'boot'/('initrd.img-'+self.release))
        with self.assertRaises(OSError): b.record_boot({'boot_records':[]}, self.report, self.root, self.release, self.boot_id, 1)

    def test_corrupt_state_not_overwritten(self):
        with self.store.locked():
            p = self.store.directory/'state.json'; p.write_text('bad'); p.chmod(0o600)
            with self.assertRaises(ValueError): self.store.load()
            self.assertEqual(p.read_text(), 'bad')

    def test_unsafe_state_and_lock(self):
        with self.store.locked():
            p = self.store.directory/'state.json'; p.write_text('{}'); p.chmod(0o664)
            with self.assertRaises(ValueError): self.store.load()
            p.unlink(); p.symlink_to(self.root/'boot'/('vmlinuz-'+self.release))
            with self.assertRaises(OSError): self.store.load()
        (self.store.directory/'lock').unlink()
        (self.store.directory/'lock').symlink_to(self.root/'boot'/('vmlinuz-'+self.release))
        with self.assertRaises(OSError):
            with self.store.locked(): pass

    def test_exclusive_lock(self):
        with self.store.locked():
            with self.assertRaises(BlockingIOError):
                with self.store.locked(): pass

    def test_offline_build_skipped(self):
        with patch.dict(os.environ, {'IULINUX_OFFLINE_BUILD':'1'}):
            self.assertFalse(b.supported_session())

    def test_package_contract(self):
        conf = SYSTEM/'etc/apt/apt.conf.d/99iulinux-boot-recovery'
        self.assertIn('/'+str(conf.relative_to(SYSTEM)), (SYSTEM.parent/'DEBIAN/conffiles').read_text().splitlines())
        for text in ('DPkg::Pre-Invoke', 'DPkg::Post-Invoke', '|| echo'):
            self.assertIn(text, conf.read_text())
        for p in (HELPER, conf):
            for prefix in ('overlay', 'packaging/iulinux-desktop/rootfs'):
                self.assertFalse((ROOT/prefix/p.relative_to(SYSTEM)).exists())
        self.assertTrue(HELPER.stat().st_mode & 0o100)
