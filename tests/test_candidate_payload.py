"""Offline package equivalence tests with real disposable Debian packages."""
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
api = runpy.run_path(str(ROOT / 'scripts/repository/check-candidate-payload.py'))


@unittest.skipUnless(shutil.which('dpkg-deb'), 'dpkg-deb required')
class CandidatePayloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pkg = 'iulinux-desktop'
        self.src = self.root / 'packaging' / self.pkg
        self.payload = self.src / 'rootfs/usr/bin'
        self.payload.mkdir(parents=True)
        self.control = self.src / 'DEBIAN'
        self.control.mkdir()
        (self.control / 'control').write_text('Package: iulinux-desktop\nVersion: 1\nArchitecture: all\nMaintainer: Test <test@example.invalid>\nDescription: Fixture\n')
        self.file = self.payload / 'tool'
        self.file.write_text('hello\n')
        self.file.chmod(0o755)
        (self.payload / 'alias').symlink_to('tool')
        self.postinst = self.control / 'postinst'
        self.postinst.write_text('#!/bin/sh\nexit 0\n')
        self.postinst.chmod(0o755)
        self.deb = self.root / 'fixture.deb'
        self.build()

    def build(self, modify=None):
        stage = self.root / 'stage'
        if stage.exists():
            shutil.rmtree(stage)
        shutil.copytree(self.src / 'rootfs', stage, symlinks=True)
        shutil.copytree(self.control, stage / 'DEBIAN', symlinks=True)
        if modify:
            modify(stage)
        subprocess.run(['dpkg-deb', '--root-owner-group', '--build', str(stage), str(self.deb)], check=True, stdout=subprocess.DEVNULL)

    def check(self):
        api['check_package'](self.root, self.pkg, self.deb)

    def test_exact(self):
        self.check()

    def test_stale_same_version(self):
        self.file.write_text('changed\n')
        with self.assertRaisesRegex(ValueError, 'changed='):
            self.check()

    def test_mode(self):
        self.file.chmod(0o644)
        with self.assertRaises(ValueError):
            self.check()

    def test_link(self):
        (self.payload / 'alias').unlink()
        (self.payload / 'alias').symlink_to('elsewhere')
        with self.assertRaises(ValueError):
            self.check()

    def test_maintainer_script(self):
        self.postinst.write_text('#!/bin/sh\nexit 1\n')
        with self.assertRaisesRegex(ValueError, 'maintainer/control'):
            self.check()

    def test_extra_binary_file(self):
        self.build(lambda stage: (stage / 'usr/bin/extra').write_text('extra'))
        with self.assertRaisesRegex(ValueError, 'extra='):
            self.check()

    def test_missing_binary_file(self):
        self.build(lambda stage: (stage / 'usr/bin/alias').unlink())
        with self.assertRaisesRegex(ValueError, 'missing='):
            self.check()

    def test_ignored_source_cache(self):
        cache = self.payload / '__pycache__'
        cache.mkdir()
        (cache / 'foo.pyc').write_bytes(b'cache')
        self.check()

    def test_generated_repository_policy(self):
        self.pkg = 'iulinux-repository'
        self.src = self.root / 'packaging' / self.pkg
        self.control = self.src / 'DEBIAN'
        self.control.mkdir(parents=True)
        (self.control / 'control').write_text('Package: iulinux-repository\nVersion: 1\nArchitecture: all\nMaintainer: Test <test@example.invalid>\nDescription: Fixture\n')
        source = self.src / 'rootfs' / api['REPO_PATH']
        source.parent.mkdir(parents=True)
        source.write_bytes(api['REPO_CONTENT'])
        source.chmod(0o644)
        self.build()
        self.check()
        source.write_bytes(api['REPO_CONTENT'].replace(b'https://irfanuruchi.github.io/', b'https://example.invalid/'))
        self.build()
        with self.assertRaises(ValueError):
            self.check()


if __name__ == '__main__':
    unittest.main()
