"""Local temporary-file tests; never modify real desktop configuration."""
import importlib.util
import json
from pathlib import Path
import os
import tempfile
import unittest
from unittest import mock

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
REL = 'usr/lib/iulinux/settings/'
spec = importlib.util.spec_from_file_location('appearance_backup', ROOT / 'packaging/iulinux-desktop/rootfs' / REL / 'appearance_backup.py')
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


class TestAppearanceBackup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cfg = Path(self.tmp.name)
        self.guard = mock.patch.object(b, 'require_user')
        self.guard.start()
        self.addCleanup(self.guard.stop)
        self.store = b.BackupStore(self.cfg, 'test-machine')
        self.path = self.cfg / 'kdeglobals'
        self.path.write_bytes(b'[General]\nColorScheme=IULinuxDark\n')
        # Fixtures must satisfy the production guard regardless of process umask.
        self.path.chmod(0o600)

    def test_list_no_mutation(self):
        self.assertEqual(self.store.list(), [])
        self.assertFalse((self.cfg / b.STORE).exists())

    def test_create_private_and_restore_with_recovery(self):
        backup = self.store.create()
        saved = self.cfg / b.STORE / backup
        self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
        self.assertEqual(saved.parent.stat().st_mode & 0o777, 0o700)
        old = self.path.read_bytes()
        self.path.write_bytes(b'new value\n')
        preview = self.store.preview(backup, 'kdeglobals')
        self.assertIn('new value', preview['diff'])
        result = self.store.restore(backup, 'kdeglobals', preview['token'])
        self.assertTrue(result['verified'])
        self.assertEqual(self.path.read_bytes(), old)
        rec = self.store.preview(result['recovery'], 'kdeglobals')
        self.assertEqual(rec['backup_sha256'], b.digest(b'new value\n'))

    def test_stale_preview_blocks(self):
        backup = self.store.create()
        self.path.write_bytes(b'first change')
        preview = self.store.preview(backup, 'kdeglobals')
        self.path.write_bytes(b'second change')
        with self.assertRaises(ValueError):
            self.store.restore(backup, 'kdeglobals', preview['token'])
        self.assertEqual(self.path.read_bytes(), b'second change')
        self.assertEqual(len(self.store.list()), 1)

    def test_tampered_data_and_machine_scope(self):
        backup = self.store.create()
        with self.assertRaises(ValueError):
            b.BackupStore(self.cfg, 'other-machine').preview(backup, 'kdeglobals')
        p = self.cfg / b.STORE / backup
        doc = json.loads(p.read_bytes())
        doc['files']['kdeglobals']['base64'] = 'YWJj'
        p.write_text(json.dumps(doc))
        with self.assertRaises(ValueError):
            self.store.preview(backup, 'kdeglobals')

    def test_allowlist_and_path_traversal(self):
        backup = self.store.create()
        for candidate, name in [('../' + backup, 'kdeglobals'), (backup, 'kwinrc'), (backup, '../kdeglobals')]:
            with self.assertRaises(ValueError):
                self.store.preview(candidate, name)

    def test_absent_snapshot_never_deletes(self):
        backup = self.store.create()
        p = self.cfg / 'breezerc'
        p.write_text('existing')
        p.chmod(0o600)
        with self.assertRaises(ValueError):
            self.store.preview(backup, 'breezerc')
        self.assertEqual(p.read_text(), 'existing')

    def test_symlink_and_oversize(self):
        self.path.unlink()
        self.path.symlink_to('/etc/passwd')
        with self.assertRaises(OSError):
            self.store.create()
        self.path.unlink()
        self.path.write_bytes(b'x' * (b.LIMIT + 1))
        self.path.chmod(0o600)
        with self.assertRaises(ValueError):
            self.store.create()

    def test_unsafe_modes_rejected(self):
        for mode in (0o664, 0o606, 0o4600):
            with self.subTest(mode=oct(mode)):
                self.path.chmod(mode)
                with self.assertRaisesRegex(ValueError, 'Unsafe or oversized file: kdeglobals'):
                    self.store.create()
        self.path.chmod(0o600)
        backup = self.store.create()
        saved = self.cfg / b.STORE / backup
        saved.chmod(0o640)
        with self.assertRaisesRegex(ValueError, 'Unsafe or oversized file:'):
            self.store.preview(backup, 'kdeglobals')

    def test_hard_link_rejected(self):
        alias = self.cfg / 'alias'
        os.link(self.path, alias)
        with self.assertRaisesRegex(ValueError, 'Unsafe or oversized file: kdeglobals'):
            self.store.create()
        alias.unlink()
        self.assertTrue(self.store.create())

    def test_unsafe_store_and_backup_links(self):
        target = self.cfg / 'other'
        target.mkdir()
        (self.cfg / b.STORE).symlink_to(target)
        with self.assertRaises(OSError):
            self.store.create()
        (self.cfg / b.STORE).unlink()
        backup = self.store.create()
        p = self.cfg / b.STORE / backup
        p.unlink()
        p.symlink_to(self.path)
        with self.assertRaises(OSError):
            self.store.preview(backup, 'kdeglobals')

    def test_no_change_and_root_gate(self):
        backup = self.store.create()
        preview = self.store.preview(backup, 'kdeglobals')
        self.assertFalse(preview['changed'])
        with self.assertRaises(ValueError):
            self.store.restore(backup, 'kdeglobals', preview['token'])
        self.guard.stop()
        with mock.patch.object(b.os, 'geteuid', return_value=0):
            with self.assertRaises(ValueError):
                self.store.list()

    def test_recovery_snapshot_failure_blocks_restore(self):
        backup = self.store.create()
        self.path.write_bytes(b'changed')
        preview = self.store.preview(backup, 'kdeglobals')
        with mock.patch.object(self.store, '_snapshot', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.store.restore(backup, 'kdeglobals', preview['token'])
        self.assertEqual(self.path.read_bytes(), b'changed')

    def test_package_copies_and_registration(self):
        for name in ('appearance_backup.py', 'pages/AppearanceBackupPage.qml', 'main.py', 'Main.qml'):
            assert_contract(self, ROOT, Path(REL) / name)
        self.assertIn('Pages.AppearanceBackupPage', (ROOT / 'packaging/iulinux-desktop/rootfs' / REL / 'Main.qml').read_text())

if __name__ == '__main__':
    unittest.main()
