import ast
import importlib.machinery
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
ROOT=Path(__file__).resolve().parents[1]/'packaging/iulinux-desktop/rootfs/usr/lib/iulinux'
loader=importlib.machinery.SourceFileLoader('kernel_status',str(ROOT/'iulinux-kernel-status'))
spec=importlib.util.spec_from_loader(loader.name,loader)
k=importlib.util.module_from_spec(spec);loader.exec_module(k)
class KernelTests(unittest.TestCase):
    def test_installed_only(self):
        self.assertEqual(k.installed_kernels('installed\tlinux-image-7.0.0-48-generic\nconfig-files\tlinux-image-7.0.0-42-generic\ninstalled\tlinux-image-generic\n'),['7.0.0-48-generic'])
    def test_unknown_inventory(self):
        self.assertIsNone(k.installed_kernels(None));self.assertIsNone(k.installed_kernels('bad'))
    def test_missing_guardian(self):
        self.assertEqual(k.guardian_state(None),'Unknown')
        self.assertEqual(k.guardian_state(''),'Configuration missing or changed')
    def test_module_mismatch(self):
        self.assertIn('mismatch',k.module_state('595','594','7.0.0-48-generic SMP','7.0.0-48-generic'))
        self.assertIn('mismatch',k.module_state('595','595','7.0.0-44-generic SMP','7.0.0-48-generic'))
    def test_module_match(self):
        self.assertIn('match',k.module_state('595','595','7.0.0-48-generic SMP','7.0.0-48-generic'))
        self.assertIn('Not loaded',k.module_state(None,None,None,'k'))
    def test_marker(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'marker';self.assertFalse(k.marker(p));p.touch();self.assertTrue(k.marker(p))
    def test_inspection_allowlist(self):
        tree=ast.parse((ROOT/'settings/main.py').read_text());n=next(x for x in ast.walk(tree) if isinstance(x,ast.FunctionDef) and x.name=='openBootInspection');n.decorator_list=[]
        proc=Mock();ns={'subprocess':proc};exec(compile(ast.Module(body=[n],type_ignores=[]),'test','exec'),ns)
        f=ns[n.name];obj=Mock();f(obj,'record-boot');proc.Popen.assert_not_called()
        f(obj,'integrity');self.assertEqual(proc.Popen.call_args.args[0][-2:],['/usr/lib/iulinux/iulinux-boot-integrity','--json'])
        f(obj,'recovery');self.assertEqual(proc.Popen.call_args.args[0][-2:],['/usr/lib/iulinux/iulinux-boot-recovery','status'])
