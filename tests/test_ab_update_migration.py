"""AB migration fixtures; no system APT writes or package transactions."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('ab_preinst', str(ROOT/'packaging/iulinux-desktop/DEBIAN/preinst'))
spec = importlib.util.spec_from_loader(loader.name, loader)
pre = importlib.util.module_from_spec(spec)
loader.exec_module(pre)

class TestABMigration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.parts = self.root/'parts'
        self.parts.mkdir()
        self.target = self.parts/'99-iulinux-update-policy'
        self.release = self.root/'os-release'
        self.release.write_text('ID=iulinux\nUBUNTU_CODENAME=resolute\n')
        self.bootstrap = self.root/'bootstrap'
        self.bootstrap.write_text(f'Dir::Etc::parts "{self.parts}";\nDir::Etc::main "{self.root}/main";\n')

    def values(self):
        return pre.parse_dump(subprocess.check_output(['/usr/bin/apt-config','dump'], env={**pre.ENV,'APT_CONFIG':str(self.bootstrap)}, text=True))

    def initialize(self, eligible_dependency=True):
        with patch.object(pre, 'CONFIG', self.target), patch.object(pre, 'dependency_state', return_value=eligible_dependency), patch.object(pre, 'apt_values', side_effect=self.values), patch.object(pre.os, 'fstat', return_value=SimpleNamespace(st_uid=0, st_mode=0o755)):
            return pre.initialize(self.release)

    def test_new_dependency_default_cannot_override_manual(self):
        self.assertIn('initialized manual', self.initialize())
        (self.parts/'20auto-upgrades').write_text('APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n')
        (self.parts/'50unattended-upgrades').write_text('Unattended-Upgrade::Allowed-Origins { "Ubuntu:resolute"; };\n')
        self.assertTrue(pre.effective_matches(self.values(), 'manual', 'resolute'))
        self.assertIn('preserved',self.initialize())

    def test_existing_explicit_modes_preserved(self):
        for mode in ('manual','security'):
            original = pre.render(mode,'resolute')
            self.target.write_bytes(original)
            self.assertIn('preserved',self.initialize())
            self.assertEqual(self.target.read_bytes(),original)

    def test_existing_unmanaged_policy_preserved(self):
        (self.parts/'90local').write_text('APT::Periodic::Unattended-Upgrade "1";\n')
        self.assertIn('preserved',self.initialize())
        self.assertFalse(self.target.exists())

    def test_preconfigured_dependency_preserved(self):
        self.assertIn('preserved',self.initialize(False))
        self.assertFalse(self.target.exists())

    def test_dangling_symlink_preserved(self):
        self.target.symlink_to(self.root/'missing')
        self.assertIn('preserved',self.initialize())
        self.assertTrue(self.target.is_symlink())

    def test_rollback_if_policy_not_effective(self):
        with patch.object(pre,'CONFIG',self.target), patch.object(pre,'dependency_state',return_value=True), patch.object(pre,'apt_values',return_value={}), patch.object(pre.os,'fstat',return_value=SimpleNamespace(st_uid=0,st_mode=0o755)):
            with self.assertRaisesRegex(ValueError,'not effective'):
                pre.initialize(self.release)
        self.assertFalse(self.target.exists())

if __name__ == '__main__':
    unittest.main()
