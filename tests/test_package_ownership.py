"""Release gate tests; no system package or rootfs mutation."""
import importlib.util
from pathlib import Path
import os
import tempfile
import unittest
from unittest import mock

PROJECT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('ownership', PROJECT / 'scripts/check-package-ownership.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class TestPackageOwnership(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name)
        self.overlay = self.project / 'overlay'
        self.overlay.mkdir()
        self.desktop = self.package('iulinux-desktop')
        self.system = self.package('iulinux-system')
        self.put(self.desktop, 'usr/lib/iulinux/app', b'app')
        self.put(self.system, 'usr/lib/iulinux/backend', b'backend')
        self.put(self.overlay, 'usr/lib/iulinux/app', b'app')

    def package(self, name):
        base = self.project / 'packaging' / name
        (base / 'DEBIAN').mkdir(parents=True)
        (base / 'DEBIAN/control').write_text(f'Package: {name}\nVersion: 1\nArchitecture: all\n')
        (base / 'rootfs').mkdir()
        return base / 'rootfs'

    def put(self, base, name, data):
        p = base / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        p.chmod(0o644)
        return p

    def test_identical_mirror_excluded(self):
        owners, versions, overlap = m.inventory(self.project)
        self.assertEqual(overlap, ['usr/lib/iulinux/app'])
        self.assertEqual(owners[overlap[0]][0], 'iulinux-desktop')
        self.assertEqual(set(versions), m.CORE)

    def test_drift_blocks(self):
        self.put(self.overlay, 'usr/lib/iulinux/app', b'wrong')
        with self.assertRaisesRegex(ValueError, 'mirror differs'):
            m.inventory(self.project)

    def test_execute_mode_drift_blocks(self):
        (self.desktop / 'usr/lib/iulinux/app').chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'mirror differs'):
            m.inventory(self.project)

    def test_two_packages_own_same_file(self):
        self.put(self.system, 'usr/lib/iulinux/app', b'app')
        with self.assertRaisesRegex(ValueError, 'ownership collision'):
            m.inventory(self.project)

    def test_symlink_ancestor_collision(self):
        (self.overlay / 'usr/lib/iulinux/app').unlink()
        (self.overlay / 'usr/lib/iulinux/app').symlink_to('/unrelated')
        (self.desktop / 'usr/lib/iulinux/app').unlink()
        self.put(self.desktop, 'usr/lib/iulinux/app/child', b'x')
        with self.assertRaisesRegex(ValueError, 'file/directory collision'):
            m.inventory(self.project)

    def test_conffile_declarations(self):
        conf = self.system.parent / 'DEBIAN/conffiles'
        conf.write_text('/usr/lib/iulinux/backend\n')
        with self.assertRaisesRegex(ValueError, 'invalid conffile'):
            m.inventory(self.project)

    def test_cache_and_gitkeep_ignored(self):
        self.put(self.system, 'usr/lib/iulinux/__pycache__/x.pyc', b'x')
        self.put(self.desktop, '.gitkeep', b'')
        owners, _, _ = m.inventory(self.project)
        self.assertEqual(len(owners), 2)

    def test_unsafe_pattern_rejected(self):
        self.put(self.overlay, 'a[1]', b'x')
        with self.assertRaisesRegex(ValueError, 'unsupported payload'):
            m.inventory(self.project)

    def test_deployed_version_and_owner(self):
        owners, versions, overlap = m.inventory(self.project)
        rootfs = self.project / 'build/rootfs'
        self.put(rootfs, 'usr/lib/iulinux/app', b'app')
        self.put(rootfs, 'usr/lib/iulinux/backend', b'backend')
        def query(root, flag, *args):
            if flag == '-W':
                return 'install ok installed\n1'
            return owners[args[0][1:]][0] + ': ' + args[0]
        # Unprivileged test fixtures cannot be chowned to root; test mode/content
        # separately from the installed-image ownership requirement.
        with mock.patch.object(m, 'query', side_effect=query), mock.patch.object(m, 'equivalent', return_value=True):
            m.verify_deployed(rootfs, owners, versions, overlap)
        with mock.patch.object(m, 'query', return_value='install ok installed\n0'):
            with self.assertRaisesRegex(ValueError, 'version/status mismatch'):
                m.verify_deployed(rootfs, owners, versions, overlap)
        with mock.patch.object(m, 'query', side_effect=lambda r, f, *a: 'install ok installed\n1' if f == '-W' else 'other: ' + a[0]), mock.patch.object(m, 'equivalent', return_value=True):
            with self.assertRaisesRegex(ValueError, 'dpkg ownership mismatch'):
                m.verify_deployed(rootfs, owners, versions, overlap)

    def test_repository_generated_path(self):
        root = self.package('iulinux-repository')
        root.rmdir()
        template = root.parent / 'templates/iulinux.sources'
        template.parent.mkdir()
        template.write_text('template')
        m.inventory(self.project)
        self.put(self.overlay, 'etc/apt/sources.list.d/iulinux.sources', b'wrong')
        with self.assertRaisesRegex(ValueError, 'competing ownership'):
            m.inventory(self.project)

    def test_actual_source(self):
        _, versions, _ = m.inventory(PROJECT)
        self.assertTrue(m.CORE <= versions.keys())


if __name__ == '__main__':
    unittest.main()
