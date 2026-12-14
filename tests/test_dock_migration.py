"""Private temporary-file and mocked Plasma transport tests; no real session writes."""
import base64
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/settings'
sys.path.insert(0, str(SETTINGS))
try:
    import appearance_backup as backup
    spec = importlib.util.spec_from_file_location('dock_migration_fixture', SETTINGS / 'dock_migration.py')
    d = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d)
finally:
    sys.path.remove(str(SETTINGS))


def panel(**changes):
    value = {'id': 4, 'screen': 0, 'width': 1920, 'height': 1080, 'offset': 0,
             'widgets': [[i + 10, d.PREFIX + name] for i, name in enumerate(
                 ('kickoff', 'icontasks', 'systemtray', 'digitalclock'))],
             'lengthMode': 'fill', 'alignment': 'left', 'floating': False, 'icon': None, 'launchers': None}
    value.update(changes)
    return value


class FakePlasma:
    def __init__(self):
        self.panel = panel()
        self.calls = []
        self.before_change = lambda: None

    def current(self):
        return copy.deepcopy(self.panel)

    def available(self):
        return list(d.APPS)

    def change(self, before, target):
        if before != self.panel:
            raise ValueError('stale Plasma identity')
        self.before_change()
        self.calls.append((copy.deepcopy(before), copy.deepcopy(target)))
        self.panel = copy.deepcopy(target)


class DockTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = Path(tmp.name)
        guard = patch.object(backup, 'require_user')
        guard.start()
        self.addCleanup(guard.stop)
        self.original = b'[Containments][4]\nplugin=org.kde.panel\n'
        (self.cfg / d.FILES[0]).write_bytes(self.original)
        (self.cfg / d.FILES[1]).write_bytes(b'[PlasmaViews]\n')
        # Fixtures represent private user-owned files regardless of host umask.
        for name in d.FILES:
            (self.cfg / name).chmod(0o600)
        self.store = backup.BackupStore(self.cfg, 'fixture-machine')
        self.plasma = FakePlasma()
        self.migration = d.Migration(self.store, self.plasma)
        self.directory = self.cfg / backup.STORE

    def apply(self):
        return self.migration.run('apply', self.migration.status()['token'])

    def restore(self):
        return self.migration.run('restore', self.migration.status()['token'])

    def test_read_only_status(self):
        state = self.migration.status()
        self.assertTrue(state['can_apply'])
        self.assertFalse(state['can_restore'])
        self.assertFalse(self.directory.exists())
        self.assertEqual(self.plasma.calls, [])

    def test_apply_restore_exact_geometry_and_saved_config(self):
        self.plasma.before_change = lambda: self.assertTrue(list(self.directory.glob('dock-*.json')))
        result = self.apply()
        self.assertTrue(result['can_restore'])
        self.assertFalse(result['can_apply'])
        self.assertEqual(self.plasma.panel, d.desired(panel(), d.APPS))
        path = self.directory / result['backup']
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        record = json.loads(path.read_text())
        self.assertEqual(base64.b64decode(record['files'][d.FILES[0]]['base64']), self.original)
        self.assertEqual(record['files'][d.FILES[0]]['sha256'], d.digest(self.original))
        self.assertEqual(self.store.list(), [])  # not confused with appearance-file backups
        result = self.restore()
        self.assertTrue(result['can_apply'])
        self.assertFalse(result['can_restore'])
        self.assertEqual(self.plasma.panel, panel())
        self.assertEqual((self.cfg / d.FILES[0]).read_bytes(), self.original)
        self.assertTrue(path.is_file())

    def test_repeat_migration_does_not_overwrite_prior_backup(self):
        first = self.apply()['backup']
        self.restore()
        second = self.apply()['backup']
        self.assertNotEqual(first, second)
        self.assertTrue((self.directory / first).is_file())
        self.assertEqual(self.migration.status()['backup'], second)

    def test_stale_preview_refuses_writes(self):
        token = self.migration.status()['token']
        self.plasma.panel['alignment'] = 'right'
        with self.assertRaisesRegex(ValueError, 'changed'):
            self.migration.run('apply', token)
        self.assertEqual(self.plasma.calls, [])
        self.assertFalse(list(self.directory.glob('dock-*.json')))

    def test_unsupported_layouts_unchanged(self):
        for p in (None, panel(lengthMode='custom'), panel(offset=20),
                  panel(widgets=[[11, d.PREFIX + 'icontasks']]),
                  panel(widgets=panel()['widgets'] + [[99, d.PREFIX + 'panelspacer']])):
            self.plasma.panel = p
            self.assertFalse(self.migration.status()['can_apply'])
        self.assertEqual(self.plasma.calls, [])

    def test_already_compact_no_changes(self):
        self.plasma.panel = d.desired(panel(), d.APPS)
        self.assertFalse(self.migration.status()['can_apply'])
        self.assertFalse(self.migration.status()['can_restore'])

    def test_compact_branding_only_restores_unset(self):
        before = panel(**d.TARGET)
        self.plasma.panel = copy.deepcopy(before)
        self.assertTrue(self.migration.status()['can_apply'])
        self.apply()
        self.assertEqual(self.plasma.panel, d.desired(before, d.APPS))
        self.restore()
        self.assertEqual(self.plasma.panel, before)

    def test_existing_pins_order_and_absent_optional_apps(self):
        before = panel(icon='custom', launchers=['applications:custom.desktop',
                       'file:///usr/share/applications/org.kde.dolphin.desktop'])
        self.plasma.panel = copy.deepcopy(before)
        with patch.object(self.plasma, 'available', return_value=[d.APPS[0], *d.APPS[-2:]]):
            self.apply()
            self.assertEqual(self.plasma.panel['launchers'], before['launchers'] +
                             ['applications:' + a for a in d.APPS[-2:]])
            self.restore()
        self.assertEqual(self.plasma.panel, before)

    def test_explicit_empty_list_is_restored(self):
        self.plasma.panel['launchers'] = []
        self.apply()
        self.restore()
        self.assertEqual(self.plasma.panel['launchers'], [])

    def test_changed_pins_block_restore(self):
        self.apply()
        self.plasma.panel['launchers'].append('applications:later.desktop')
        self.assertFalse(self.migration.status()['can_restore'])

    def test_missing_primary_app_blocks_apply(self):
        with patch.object(self.plasma, 'available', return_value=list(d.APPS[:-1])):
            self.assertFalse(self.migration.status()['can_apply'])
        self.assertEqual(self.plasma.calls, [])

    def test_application_inventory_change_invalidates_preview(self):
        token = self.migration.status()['token']
        with patch.object(self.plasma, 'available', return_value=list(d.APPS[1:])):
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.migration.run('apply', token)
        self.assertEqual(self.plasma.calls, [])

    def old_record(self):
        before = d.legacy_projection(panel())
        target = {**before, **d.TARGET}
        with self.store.opened(create=True) as (cfg, directory):
            name = self.migration.save(cfg, directory, before, target)
        path = self.directory / name
        record = json.loads(path.read_text())
        record['version'] = 1
        path.write_text(json.dumps(record))
        self.plasma.panel = {**panel(), **d.TARGET}
        return path

    def test_legacy_restore_does_not_touch_branding(self):
        self.old_record()
        self.plasma.panel['icon'] = 'my-custom-icon'
        self.restore()
        self.assertEqual(self.plasma.panel, panel(icon='my-custom-icon'))

    def test_extend_active_legacy_record_and_restore_original_geometry(self):
        old = self.old_record()
        self.assertTrue(self.migration.status()['can_apply'])
        self.assertTrue(self.migration.status()['can_restore'])
        self.apply()
        self.assertTrue(old.exists())
        self.restore()
        self.assertEqual(self.plasma.panel, panel())

    def test_extra_widgets_preserved(self):
        self.plasma.panel['widgets'].append([40, d.PREFIX + 'notes'])
        before = self.plasma.current()
        self.apply()
        self.assertEqual(self.plasma.panel['widgets'], before['widgets'])
        self.restore()
        self.assertEqual(self.plasma.panel, before)

    def test_different_identity_prevents_restore(self):
        self.apply()
        self.plasma.panel['widgets'].append([55, d.PREFIX + 'notes'])
        state = self.migration.status()
        self.assertFalse(state['can_restore'])
        with self.assertRaisesRegex(ValueError, 'not available'):
            self.restore()
        self.assertEqual(len(self.plasma.calls), 1)

    def test_unrelated_geometry_prevents_restore(self):
        self.apply()
        self.plasma.panel['alignment'] = 'right'
        self.assertFalse(self.migration.status()['can_restore'])

    def test_failure_after_partial_change_keeps_recovery(self):
        def fail(before, target):
            self.plasma.panel['lengthMode'] = 'fit'
            raise ValueError('transport interrupted')
        with patch.object(self.plasma, 'change', side_effect=fail):
            with self.assertRaisesRegex(ValueError, 'interrupted'):
                self.apply()
        self.assertTrue(self.migration.status()['can_restore'])
        self.restore()
        self.assertEqual(self.plasma.panel, panel())

    def test_missing_backup_input_refuses_mutation(self):
        (self.cfg / d.FILES[0]).unlink()
        with self.assertRaises(FileNotFoundError):
            self.apply()
        self.assertEqual(self.plasma.calls, [])

    def test_writable_by_others_input_refused_without_mutation(self):
        for name in d.FILES:
            source = self.cfg / name
            for mode in (0o664, 0o606):
                with self.subTest(name=name, mode=oct(mode)):
                    source.chmod(mode)
                    try:
                        with self.assertRaisesRegex(ValueError, 'Unsafe or oversized file'):
                            self.apply()
                        self.assertEqual(source.stat().st_mode & 0o777, mode)
                        self.assertEqual(self.plasma.calls, [])
                        self.assertFalse(list(self.directory.glob('dock-*.json')))
                    finally:
                        source.chmod(0o600)

    def test_symlink_input_refused(self):
        source = self.cfg / d.FILES[0]
        source.unlink()
        source.symlink_to(self.cfg / d.FILES[1])
        with self.assertRaises(OSError):
            self.apply()
        self.assertEqual(self.plasma.calls, [])

    def test_bad_checksum_blocks_restore(self):
        result = self.apply()
        path = self.directory / result['backup']
        data = json.loads(path.read_text())
        data['files'][d.FILES[0]]['sha256'] = 'wrong'
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'integrity'):
            self.restore()
        self.assertEqual(len(self.plasma.calls), 1)

    def test_foreign_machine_blocks_restore(self):
        self.apply()
        self.migration.store = backup.BackupStore(self.cfg, 'other-machine')
        with self.assertRaisesRegex(ValueError, 'foreign'):
            self.restore()

    def test_invalid_panel_payload_rejected(self):
        for p in (panel(id=True), panel(widgets=[[10, 'invalid name']]), panel(floating='true')):
            with self.assertRaises(ValueError):
                d.validate_panel(p)


if __name__ == '__main__':
    unittest.main()
