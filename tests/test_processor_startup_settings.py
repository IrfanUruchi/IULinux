import runpy
import unittest
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]/'packaging/iulinux-desktop/rootfs'
API=runpy.run_path(str(ROOT/'usr/lib/iulinux/iulinux-processor-power-startup'))
class StartupSettingsTests(unittest.TestCase):
    def test_gui_command_scope(self):
        auth=API['authorize_command']
        auth(0,True,['enable','16','39']);auth(0,True,['disable'])
        for args in (['restore'],['remember','16','39'],['forget'],['check'],['enable','1'],['enable','-1','39'],['disable','extra']):
            with self.assertRaises(ValueError):auth(0,True,args)
        with self.assertRaises(ValueError):auth(1000,True,['disable'])
    def test_remember_before_enable(self):
        f=API['dispatch'];calls=[]
        with patch.dict(f.__globals__,{'operate':lambda *a:calls.append(a[1:]),'set_service':lambda e:calls.append(e)}):
            f({},'enable',['16','39'])
        self.assertEqual(calls,[('remember',['16','39']),True])
    def test_invalid_record_never_enables(self):
        f=API['dispatch']
        def reject(*a):raise ValueError('invalid')
        with patch.dict(f.__globals__,{'operate':reject,'set_service':lambda e:self.fail('enabled after rejection')}):
            with self.assertRaises(ValueError):f({},'enable',['16','39'])
    def test_disable_revokes_record_first(self):
        f=API['dispatch'];calls=[]
        with patch.dict(f.__globals__,{'operate':lambda *a:calls.append(a[1:]),'set_service':lambda e:calls.append(e)}):
            f({},'disable',[])
        self.assertEqual(calls,[('forget',[]),False])
    def test_explicit_admin_authorization(self):
        p=ET.parse(ROOT/'usr/share/polkit-1/actions/com.iulinux.processor-power.policy')
        a=p.find("action[@id='com.iulinux.processor-power.startup']")
        self.assertEqual(a.findtext('defaults/allow_active'),'auth_admin')
        self.assertEqual(a.findtext('defaults/allow_inactive'),'no')
        self.assertEqual(a.findtext('defaults/allow_any'),'no')
        self.assertEqual(a.findtext("annotate[@key='org.freedesktop.policykit.exec.path']"),'/usr/lib/iulinux/iulinux-processor-power-startup')
