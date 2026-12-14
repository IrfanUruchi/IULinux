"""Offline firmware discovery and review guard regressions; no real fwupd writes."""
import ast
import copy
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import time
import tempfile
import unittest
from unittest.mock import Mock, patch

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'overlay/usr/lib/iulinux'
loader = importlib.machinery.SourceFileLoader('firmware_status', str(ROOT/'packaging/iulinux-system/rootfs/usr/lib/iulinux/iulinux-firmware-status'))
spec = importlib.util.spec_from_loader(loader.name, loader)
fw = importlib.util.module_from_spec(spec)
loader.exec_module(fw)

DEVICE = {'Name':'Firmware', 'DeviceId':'test', 'Version':'1',
          'Flags':['supported','updatable'], 'Releases':[{'AppstreamId':'com.example.firmware',
          'Version':'2', 'RemoteId':'lvfs', 'Flags':['trusted-metadata','is-upgrade']}]}

class TestFirmwareReview(unittest.TestCase):
    def report(self, device=DEVICE, age=10, enabled=True, inventory=None, candidates=None):
        remotes = {'Remotes':[{'Id':'lvfs', 'Enabled':enabled, 'Mtime':1000-age, 'RefreshInterval':100}]}
        def query(args):
            data = {'get-remotes':remotes, 'get-devices':{'Devices':[device] if inventory is None else inventory}, 'get-updates':{'Devices':[device] if candidates is None else candidates}}[args[-1]]
            return {'ok':True,'data':data,'trailing_output':False,'stderr':''}
        with patch.object(fw,'executable',return_value=True), patch.object(fw,'now_seconds',return_value=1000), patch.object(fw,'query_json',side_effect=query), patch.object(fw,'run',return_value={'returncode':0,'stdout':'','stderr':''}):
            return fw.build_report()

    def test_stable_fresh_candidate(self):
        self.assertEqual(self.report()['reviewable_count'],1)
    def test_stale_or_disabled_remote_blocks(self):
        for result in (self.report(age=101), self.report(enabled=False)):
            self.assertEqual(result['reviewable_count'],0)
            self.assertTrue(result['updates'][0]['review_blockers'])
    def test_testing_remote_blocks(self):
        d=copy.deepcopy(DEVICE); d['Releases'][0]['RemoteId']='lvfs-testing'
        self.assertFalse(self.report(d)['updates'][0]['reviewable'])
    def test_device_problem_blocks(self):
        d=copy.deepcopy(DEVICE); d['Problems']=['require-ac-power']
        self.assertFalse(self.report(d)['updates'][0]['reviewable'])
    def test_not_updatable_blocks(self):
        d=copy.deepcopy(DEVICE); d['Flags']=['supported']
        self.assertFalse(self.report(d)['updates'][0]['reviewable'])
    def test_malformed_candidate_unavailable(self):
        d=copy.deepcopy(DEVICE); d['Releases']=[]
        self.assertFalse(self.report(d)['available'])
    def test_no_updates_exit_code(self):
        with patch.object(fw,'executable',return_value=True), patch.object(fw,'run',return_value={'returncode':2,'stdout':'','stderr':''}):
            self.assertEqual(fw.query_json(['get-updates'])['data'],{'Devices':[]})
            self.assertTrue(fw.query_json(['get-updates'])['ok'])
            self.assertFalse(fw.query_json(['get-devices'])['ok'])
    def test_error_not_empty_success(self):
        for rc, text in [(1,''),(0,'{}'),(0,'{"Devices":[null]}'),(2,'{"Error":"bad"}')]:
            with patch.object(fw,'executable',return_value=True), patch.object(fw,'run',return_value={'returncode':rc,'stdout':text,'stderr':''}):
                self.assertFalse(fw.query_json(['get-updates'])['ok'])
    def test_review_route_requires_current_eligible_candidate(self):
        tree=ast.parse((ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux' / 'settings/main.py').read_text())
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='SystemBackend')
        fn=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='reviewFirmwareUpdate'); fn.decorator_list=[]
        ns={'json':json,'time':time}; exec(compile(ast.Module(body=[fn],type_ignores=[]),'<review>','exec'),ns)
        backend=Mock(); backend._firmware_busy=False; backend._firmware_report_at=time.monotonic(); backend._firmware_json=json.dumps(self.report())
        review=ns['reviewFirmwareUpdate']
        review(backend,'com.other.firmware'); backend._openDiscover.assert_not_called()
        review(backend,'com.example.firmware'); backend._openDiscover.assert_called_once_with(['--application','appstream://com.example.firmware'])
        backend._openDiscover.reset_mock(); backend._firmware_busy=True
        review(backend,'com.example.firmware'); backend._openDiscover.assert_not_called()
        backend._firmware_busy=False; backend._firmware_report_at=time.monotonic()-301
        review(backend,'com.example.firmware'); backend._openDiscover.assert_not_called()
    def test_inventory_identity_and_version(self):
        changed=copy.deepcopy(DEVICE); changed['Version']='newer'
        for inventory in ([], [DEVICE, DEVICE], [changed]):
            self.assertFalse(self.report(inventory=inventory)['updates'][0]['reviewable'])

    def test_current_inventory_problems_block(self):
        current=copy.deepcopy(DEVICE); current['Problems']=['require-ac-power']
        self.assertFalse(self.report(inventory=[current])['updates'][0]['reviewable'])

    def test_pending_activation_blocks_other_updates(self):
        for state in ('pending', 'needs-reboot'):
            other={'DeviceId':'other','UpdateState':state}
            report=self.report(inventory=[DEVICE,other])
            self.assertEqual(report['pending_activation_count'],1)
            self.assertFalse(report['updates'][0]['reviewable'])

    def test_reboot_flag_is_not_pending_state(self):
        d=copy.deepcopy(DEVICE); d['Flags'].append('needs-reboot')
        report=self.report(d)
        self.assertEqual(report['pending_activation_count'],0)
        self.assertTrue(report['updates'][0]['reviewable'])
        self.assertTrue(report['updates'][0]['needs_reboot'])

    def test_revocation_requires_separate_review(self):
        for protocol in ('org.uefi.dbx2','org.uefi.db','org.uefi.kek','org.uefi.sbat'):
            d=copy.deepcopy(DEVICE); d['Releases'][0]['Protocol']=protocol
            item=self.report(d)['updates'][0]
            self.assertTrue(item['secure_boot_database'])
            self.assertFalse(item['reviewable'])
        current=copy.deepcopy(DEVICE); current['Plugin']='uefi_dbx'
        self.assertFalse(self.report(inventory=[current])['updates'][0]['reviewable'])

    def test_duplicate_candidate_blocks(self):
        other=copy.deepcopy(DEVICE); other['DeviceId']='other'
        report=self.report(inventory=[DEVICE,other],candidates=[DEVICE,other])
        self.assertEqual(report['reviewable_count'],0)

    def test_secure_boot_variable(self):
        with tempfile.TemporaryDirectory() as tmp:
            efi=Path(tmp)/'efi'
            self.assertEqual(fw.secure_boot_state(efi),'efi-not-visible')
            (efi/'efivars').mkdir(parents=True)
            path=efi/'efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c'
            self.assertEqual(fw.secure_boot_state(efi),'unknown')
            for value,expected in ((b'\x07\x00\x00\x00\x01','enabled'),(b'\x07\x00\x00\x00\x00','disabled'),(b'bad','unknown')):
                path.write_bytes(value)
                self.assertEqual(fw.secure_boot_state(efi),expected)

    def test_package_copies_match(self):
        package=ROOT/'packaging/iulinux-desktop/rootfs/usr/lib/iulinux'
        for name in ('iulinux-firmware-status','settings/main.py','settings/pages/AppsUpdatesPage.qml'):
            assert_contract(self, ROOT, 'usr/lib/iulinux/' + name)
