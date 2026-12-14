"""Read-only policy regression tests; execute only isolated pure functions."""
import ast
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/appstore'


def extract(file, names, namespace):
    tree = ast.parse((APP / file).read_text())
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert len(nodes) == len(names)
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])), file, 'exec'), namespace)
    return namespace


class TestGuardedStore(unittest.TestCase):
    def setUp(self):
        self.run = Mock()
        self.ns = extract('packagekit_apply.py', {'refuse', 'signature', '_canonical_apt_identity',
            'validate_plan', 'installed_snapshot', 'installed', 'verify_result'},
            dict(SUCCESS=1, INSTALLING=12, REMOVING=13, MAX_ROWS=600, subprocess=SimpleNamespace(run=self.run)))
        self.identity = 'kcalc;1:2.0;amd64;ubuntu-resolute-universe'

    def plan(self, action='install', rows=None):
        rows = rows or [self.identity]
        return dict(action=action, requested_package='kcalc', resolved_package_id=self.identity,
                    simulated=True, read_only=True, transaction_exit_code=1, package_count=len(rows),
                    packages=[dict(package_id=i, info_code=12 if action=='install' else 13) for i in rows])

    def test_all_dependency_origins_validated(self):
        for source in ('unexpected:ubuntu-resolute-main', 'ubuntu-resolute-main:other', 'third-party'):
            p = self.plan(rows=[self.identity, 'dep;1;amd64;'+source])
            with self.assertRaises(RuntimeError): self.ns['validate_plan']('install', 'kcalc', p, p)

    def test_duplicate_canonical_dependency_rejected(self):
        p = self.plan(rows=[self.identity, 'dep;1;amd64;ubuntu-main', 'dep;1;amd64;+auto:ubuntu-main'])
        with self.assertRaises(RuntimeError): self.ns['validate_plan']('install','kcalc',p,p)

    def test_invalid_operation_rejected(self):
        p = self.plan('upgrade')
        with self.assertRaises(RuntimeError): self.ns['validate_plan']('upgrade','kcalc',p,p)

    def test_database_failure_is_not_absence(self):
        self.run.return_value = SimpleNamespace(returncode=1, stdout='')
        with self.assertRaises(RuntimeError): self.ns['installed']('kcalc')

    def test_database_state_readback(self):
        self.run.return_value = SimpleNamespace(returncode=0, stdout='kcalc\tamd64\tinstalled\t1:2.0\nfoo\tall\tconfig-files\t1\n')
        result = self.ns['installed_snapshot']()
        self.assertEqual(result[('kcalc','amd64')], ('installed','1:2.0'))
        self.assertTrue(self.ns['installed']('kcalc'))
        self.assertFalse(self.ns['installed']('foo'))

    def test_post_install_checks_all_dependencies(self):
        p = self.plan(rows=[self.identity,'dep;1;all;ubuntu-main'])
        valid = {('kcalc','amd64'):('installed','1:2.0'), ('dep','all'):('installed','1')}
        self.ns['verify_result']('install',p,valid)
        for invalid in ({('kcalc','amd64'):('installed','1:2.0')},
                        {**valid, ('dep','all'):('installed','2')},
                        {**valid, ('dep','all'):('half-configured','1')}):
            with self.assertRaises(RuntimeError): self.ns['verify_result']('install',p,invalid)

    def test_remove_requires_absent_or_config_files(self):
        p = self.plan('remove')
        for value in ('installed','half-configured','unpacked'):
            with self.assertRaises(RuntimeError):
                self.ns['verify_result']('remove',p,{('kcalc','amd64'):(value,'1:2.0')})
        self.ns['verify_result']('remove',p,{})
        self.ns['verify_result']('remove',p,{('kcalc','amd64'):('config-files','1:2.0')})

    def test_required_and_important_packages_are_protected(self):
        n=extract('packagekit_preview.py',{'_dpkg_status'},dict(subprocess=SimpleNamespace(run=self.run)))
        for priority in ('required','important'):
            self.run.return_value=SimpleNamespace(returncode=0,stdout='install ok installed\t1\tamd64\tno\tno\t'+priority)
            with self.assertRaises(RuntimeError): n['_dpkg_status']('core')
        self.run.return_value=SimpleNamespace(returncode=0,stdout='install ok installed\t1\tamd64\tno\tno\toptional')
        self.assertEqual(n['_dpkg_status']('kcalc'),('1','amd64'))

    def test_package_copies_match(self):
        for file in ('main.py','Main.qml','packagekit_preview.py','packagekit_apply.py'):
            assert_contract(self, ROOT, 'usr/lib/iulinux/appstore/' + file)

if __name__ == '__main__': unittest.main()
