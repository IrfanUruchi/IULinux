import copy
import runpy
import unittest
from pathlib import Path
from test_rog_beta2_power import status_report, make_policy_report, writer

API=runpy.run_path(str(Path(__file__).resolve().parents[1]/'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/iulinux-processor-power-startup'))

class StartupTests(unittest.TestCase):
    def setUp(self):
        self.status=status_report()
        self.report=make_policy_report(self.status)
        self.report.update(machine={'bios_version':'G615LM.340'}, policy_match=True, firmware_validated=True)
        self.mid='1'*32
    def test_identity_changes(self):
        fp=API['identity'](self.report,self.mid)
        self.assertNotEqual(fp,API['identity'](self.report,'2'*32))
        other=copy.deepcopy(self.report);other['machine']['bios_version']='new'
        self.assertNotEqual(fp,API['identity'](other,self.mid))
        other=copy.deepcopy(self.report);other['policy']['session_control']['recommended']['pl1_w']=40
        self.assertNotEqual(fp,API['identity'](other,self.mid))
    def test_policy_opt_in_required(self):
        r=copy.deepcopy(self.report);r['policy']['session_control']['startup_restore_opt_in']=False
        with self.assertRaises(ValueError):API['identity'](r,self.mid)
    def test_firmware_rejected(self):
        r=dict(self.report,firmware_validated=False)
        with self.assertRaises(ValueError):API['identity'](r,self.mid)
    def test_record_binding(self):
        fp=API['identity'](self.report,self.mid)
        record=dict(version=1,identity=fp,pl1_w=16,pl2_w=39)
        self.assertEqual(API['record_values'](record,fp),(16,39))
        for bad in [dict(record,identity='wrong'),dict(record,version=True),dict(record,extra=1)]:
            with self.assertRaises(ValueError):API['record_values'](bad,fp)
    def test_range_validation(self):
        for pair in [(16,39),(175,175)]:
            self.assertEqual(API['validate_pair'](writer,self.report,self.status,*pair),pair)
        for pair in [(True,39),(40,16),(0,39)]:
            with self.assertRaises(ValueError):API['validate_pair'](writer,self.report,self.status,*pair)
        with self.assertRaises(SystemExit):API['validate_pair'](writer,self.report,self.status,176,176)
