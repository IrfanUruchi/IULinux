import ast
import importlib.machinery
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch, Mock
ROOT=Path(__file__).resolve().parents[1]/'packaging/iulinux-desktop/rootfs/usr/lib/iulinux'
loader=importlib.machinery.SourceFileLoader('apps_k9',str(ROOT/'iulinux-apps-status'))
spec=importlib.util.spec_from_loader(loader.name,loader)
apps=importlib.util.module_from_spec(spec);loader.exec_module(apps)
class UpdateSettingsTests(unittest.TestCase):
    def query(self,rc,out,err=''):
        with patch.object(apps,'executable',return_value=True),patch.object(apps,'run',return_value=(rc,out,err)):
            return apps.available_updates()
    def test_failed_query_unknown(self):
        self.assertFalse(self.query(100,'','APT failed')['available'])
    def test_empty_query_success(self):
        r=self.query(0,'Listing...');self.assertTrue(r['available']);self.assertEqual(r['count'],0)
    def test_valid_listing(self):
        r=self.query(0,'Listing...\niulinux-system/resolute-alpha 0.2 all [upgradable from: 0.1]\nlibfoo/resolute 2 i386 [upgradable from: 1]')
        self.assertTrue(r['available']);self.assertEqual((r['count'],r['iulinux_count']),(2,1))
    def test_malformed_unknown(self):
        self.assertFalse(self.query(0,'unexpected output')['available'])
    def test_fixed_update_handoff(self):
        tree=ast.parse((ROOT/'settings/main.py').read_text())
        n=next(x for x in ast.walk(tree) if isinstance(x,ast.FunctionDef) and x.name=='openGuardedSystemUpdate');n.decorator_list=[]
        proc=Mock();ns={'subprocess':proc};exec(compile(ast.Module(body=[n],type_ignores=[]),'test','exec'),ns)
        obj=Mock();f=ns[n.name];f(obj,'full-upgrade');proc.Popen.assert_not_called();f(obj,'upgrade')
        cmd=proc.Popen.call_args.args[0];self.assertEqual(cmd[:3],['/usr/bin/xdg-terminal-exec','/usr/bin/bash','-c']);self.assertEqual(cmd[-1],'upgrade');self.assertIn('/usr/bin/sudo /usr/bin/iulinux-update "$1"',cmd[3]);self.assertNotIn('-y',cmd)
