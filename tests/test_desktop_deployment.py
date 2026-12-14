"""Synthetic source/deployment contract tests; no host package or service changes."""
import importlib.util
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

PROJECT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('deployment', PROJECT / 'scripts/check-desktop-deployment.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class TestDesktopDeployment(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.o = self.root / 'overlay'
        self.p = self.root / d.PKG / 'rootfs'
        for rel in d.REQUIRED | d.PACKAGE_ONLY:
            a, b = self.o / rel, self.p / rel
            targets = (b,) if d.package_only(rel) else (a, b)
            for target in targets:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(PROJECT / d.PKG / 'rootfs' / rel, target, follow_symlinks=False)
        target = self.root / d.SYSTEM_PKG / 'rootfs' / d.SYSTEM_FIRMWARE
        target.parent.mkdir(parents=True)
        shutil.copy2(PROJECT / d.SYSTEM_PKG / 'rootfs' / d.SYSTEM_FIRMWARE, target)
        for rel in d.SYSTEM_RECOVERY:
            target = self.root / d.SYSTEM_PKG / 'rootfs' / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PROJECT / d.SYSTEM_PKG / 'rootfs' / rel, target)
        target = self.root / d.SYSTEM_PKG / 'DEBIAN'
        shutil.copytree(PROJECT / d.SYSTEM_PKG / 'DEBIAN', target)
        metadata = self.root / d.PKG / 'DEBIAN'
        shutil.copytree(PROJECT / d.PKG / 'DEBIAN', metadata)

    def test_package_only_reintroduction_fails(self):
        rel = d.LIB + 'settings/Main.qml'
        target = self.o / rel
        target.parent.mkdir(parents=True)
        shutil.copy2(self.p / rel, target)
        self.assertTrue(any('must not appear in overlay' in e for e in d.audit(self.root)))

    def test_missing_package_only_module_fails(self):
        (self.p / d.LIB / 'appstore/transaction_eligibility.py').unlink()
        self.assertTrue(any('missing from desktop package' in e for e in d.audit(self.root)))

    def test_conffile_cannot_be_reintroduced(self):
        rel = 'etc/iulinux/power-automation.json'
        target = self.o / rel
        target.parent.mkdir(parents=True)
        shutil.copy2(self.p / rel, target)
        self.assertTrue(any('must not appear in overlay' in e for e in d.audit(self.root)))

    def test_firmware_duplicate_and_missing_system_payload(self):
        rel = d.SYSTEM_FIRMWARE
        src = self.root / d.SYSTEM_PKG / 'rootfs' / rel
        shutil.copy2(src, self.p / rel)
        self.assertTrue(any('must be owned only by iulinux-system' in e for e in d.audit(self.root)))
        (self.p / rel).unlink()
        src.unlink()
        self.assertTrue(any('missing or non-executable system payload' in e for e in d.audit(self.root)))

    def test_firmware_migration_metadata_required(self):
        control = self.root / d.SYSTEM_PKG / 'DEBIAN/control'
        control.write_text(control.read_text().replace('Replaces:', 'X-Replaces:'))
        self.assertTrue(any('missing versioned Breaks/Replaces' in e for e in d.audit(self.root)))

    def test_fixture_passes(self):
        self.assertEqual(d.audit(self.root), [])

    def test_actual_source(self):
        self.assertEqual(d.audit(PROJECT), [])

    def test_missing_required_copy(self):
        (self.p / d.EXEC[0]).unlink()
        self.assertTrue(any('missing from desktop package' in e for e in d.audit(self.root)))

    def test_content_and_mode_drift(self):
        (self.p / d.EXEC[0]).write_text('different')
        (self.p / d.EXEC[1]).chmod(0o644)
        errors = d.audit(self.root)
        self.assertTrue(any('different file contents' in e for e in errors))
        self.assertTrue(any('different execute permissions' in e for e in errors))

    def test_symlink_target_drift(self):
        path = self.p / d.GENERATOR
        path.unlink()
        path.symlink_to('/unexpected')
        self.assertTrue(any('different symbolic-link targets' in e for e in d.audit(self.root)))

    def test_optional_single_tree_file_and_cache(self):
        (self.o / 'optional').write_text('overlay only')
        for base in (self.o, self.p):
            path = base / '__pycache__'
            path.mkdir()
            (path / 'cache.pyc').write_text(str(base))
        self.assertEqual(d.audit(self.root), [])

    def test_policy_target_and_dependency(self):
        rel = next(iter(d.POLICIES))
        for base in (self.o, self.p):
            p = base / rel
            p.write_text(p.read_text().replace(d.POLICIES[rel][1], '/wrong'))
        control = self.root / d.PKG / 'DEBIAN/control'
        control.write_text(control.read_text().replace('fwupd, ', '', 1))
        errors = d.audit(self.root)
        self.assertTrue(any('unexpected polkit' in e for e in errors))
        self.assertTrue(any('required package missing: fwupd' in e for e in errors))

    def test_python_must_be_predependency(self):
        control = self.root / d.PKG / 'DEBIAN/control'
        original = control.read_text()
        self.assertIn('python3', d.mandatory_dependencies(original, 'Pre-Depends'))
        changed = original.replace('Pre-Depends: python3\n', '', 1)
        changed = changed.replace('Depends: ', 'Depends: python3, ', 1)
        control.write_text(changed)
        self.assertIn('Pre-Depends: python3 required for preinst', d.audit(self.root))

    def test_optional_python_predependency_rejected(self):
        control = self.root / d.PKG / 'DEBIAN/control'
        original = control.read_text()
        control.write_text(original.replace('Pre-Depends: python3', 'Pre-Depends: python3 | python3-minimal', 1))
        errors = d.audit(self.root)
        self.assertIn('Pre-Depends: python3 required for preinst', errors)
        self.assertIn('Depends/Pre-Depends: required package missing: python3', errors)

    def test_preinst_required_and_executable(self):
        preinst = self.root / d.PKG / 'DEBIAN/preinst'
        preinst.chmod(0o644)
        self.assertIn('preinst missing or not executable', d.audit(self.root))
        preinst.unlink()
        self.assertIn('preinst missing or not executable', d.audit(self.root))

    def test_mandatory_dependency_fields(self):
        control = ('Package: sample\nPre-Depends: python3 (>= 3.12),\n'
                   ' fwupd | alternative\nDepends: kscreen, packagekit\n'
                   'Recommends: fwupd\n')
        self.assertEqual(d.mandatory_dependencies(control, 'Pre-Depends'), {'python3'})
        self.assertEqual(d.mandatory_dependencies(control, 'Depends'), {'kscreen', 'packagekit'})
        self.assertEqual(d.mandatory_dependencies('Pre-Depends: python3\nPre-Depends: other\n', 'Pre-Depends'), set())

    def test_service_command(self):
        rel, command = next(iter(d.UNITS.items()))
        for base in (self.o, self.p):
            p = base / rel
            p.write_text(p.read_text().replace(command, 'ExecStart=/usr/bin/false'))
        self.assertTrue(any('expected service command missing' in e for e in d.audit(self.root)))

    def test_deployed_mode_and_content(self):
        a = self.o / d.EXEC[0]
        b = self.root / 'deployed'
        shutil.copy2(a, b)
        b.chmod(0o777)
        errors = []
        d.compare(a, b, d.EXEC[0], errors, deployed=True)
        self.assertTrue(any('unsafe deployed mode' in e for e in errors))
        b.write_text('different')
        errors = []
        d.compare(a, b, d.EXEC[0], errors, deployed=True)
        self.assertTrue(any('different file contents' in e for e in errors))

    def test_fresh_manual_policy_verified_with_mock_apt_config(self):
        rootfs = self.root / 'build/rootfs'
        conf = rootfs / 'etc/apt/apt.conf.d'
        conf.mkdir(parents=True)
        release = rootfs / 'usr/lib/os-release'
        release.parent.mkdir(parents=True)
        release.write_text('ID=iulinux\nUBUNTU_CODENAME=resolute\n')
        with mock.patch.object(d.os, 'geteuid', return_value=0), \
             mock.patch.object(d.subprocess, 'run', return_value=mock.Mock(stdout='')) as run:
            with self.assertRaisesRegex(ValueError, 'effective image APT policy differs'):
                d.initialize_manual(self.root, rootfs)
        fragment = conf / '99-iulinux-update-policy'
        self.assertIn('APT::Periodic::Unattended-Upgrade "0";', fragment.read_text())
        self.assertEqual(fragment.stat().st_mode & 0o777, 0o644)
        self.assertEqual(run.call_args.args[0][1], str(rootfs))

    def test_initialize_refuses_existing_fragment_and_noncanonical_path(self):
        rootfs = self.root / 'build/rootfs'
        conf = rootfs / 'etc/apt/apt.conf.d'
        conf.mkdir(parents=True)
        release = rootfs / 'usr/lib/os-release'
        release.parent.mkdir(parents=True)
        release.write_text('ID=iulinux\nUBUNTU_CODENAME=resolute\n')
        policy = self.o / d.LIB / 'iulinux-update-policy'
        self.assertTrue(policy.is_file())
        fragment = conf / '99-iulinux-update-policy'
        fragment.write_text('administrator policy')
        with mock.patch.object(d.os, 'geteuid', return_value=0):
            with self.assertRaises(FileExistsError):
                d.initialize_manual(self.root, rootfs)
            with self.assertRaises(ValueError):
                d.initialize_manual(self.root, Path('/'))
        self.assertEqual(fragment.read_text(), 'administrator policy')


if __name__ == '__main__':
    unittest.main()
