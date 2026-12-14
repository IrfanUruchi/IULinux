from test_update_guardian import guard, payload, remove, upgrade
from unittest.mock import patch
import unittest

RUN='7.0.0-44-generic'; TARGET='7.0.0-48-generic'; STEM='linux-modules-nvidia-595-open-'
V='595.112.07-0ubuntu0.26.04.1'
class NvidiaRepairTests(unittest.TestCase):
    def setUp(self):
        self.rows=[remove(STEM+'7.0.0-42-generic'),remove(STEM+'7.0.0-43-generic'),upgrade(STEM+RUN),upgrade(STEM+TARGET),upgrade(STEM+'generic'),upgrade('nvidia-driver-595-open',new=V),upgrade('nvidia-kernel-common-595',new=V),upgrade('nvidia-firmware-595-595.112.07',new=V),upgrade('libnvidia-gl-595',new=V)]
        for name, replacement in [('kernel_artifacts', lambda k: True),('recorded_kernels',lambda: set()),('artifact',lambda a: ('a'*64,'nvidia-dkms-595-open (= '+V+')'))]:
            p=patch.object(guard,name,replacement); p.start(); self.addCleanup(p.stop)
    def digest(self,rows=None):
        return guard.repair_digest(guard.parse(payload(*(self.rows if rows is None else rows))),RUN,TARGET,'boot-a')
    def test_matching_plan(self):
        self.assertRegex(self.digest(),r'^[a-f0-9]{64}$')
    def test_default_still_blocks(self):
        self.assertEqual(len(guard.violations(guard.parse(payload(*self.rows)))),2)
    def test_running_removal(self):
        with self.assertRaises(ValueError): self.digest(self.rows+[remove(STEM+RUN)])
    def test_target_removal(self):
        with self.assertRaises(ValueError): self.digest(self.rows+[remove(STEM+TARGET)])
    def test_recorded_fallback_removal(self):
        with patch.object(guard,'recorded_kernels',return_value={'7.0.0-43-generic'}):
            with self.assertRaises(ValueError): self.digest()
    def test_core_removal(self):
        with self.assertRaises(ValueError): self.digest(self.rows+[remove('iulinux-system')])
    def test_unrelated_upgrade(self):
        with self.assertRaises(ValueError): self.digest(self.rows+[upgrade('apt')])
    def test_missing_replacement(self):
        with self.assertRaises(ValueError): self.digest([r for r in self.rows if not r.startswith(STEM+RUN+' ')])
    def test_missing_boot_artifact(self):
        with patch.object(guard,'kernel_artifacts',return_value=False):
            with self.assertRaises(ValueError): self.digest()
    def test_wrong_built_using(self):
        with patch.object(guard,'artifact',return_value=('a'*64,'wrong')):
            with self.assertRaises(ValueError): self.digest()
    def test_digest_changes(self):
        first=self.digest()
        with patch.object(guard,'artifact',return_value=('b'*64,'nvidia-dkms-595-open (= '+V+')')):
            self.assertNotEqual(first,self.digest())
    def test_options(self):
        data=b'VERSION 3\nIULinux::Guardian::NvidiaRepairTarget='+TARGET.encode()+b'\nIULinux::Guardian::NvidiaRepairApproval=review\n\n'
        self.assertEqual(guard.repair_options(data),(TARGET,'review'))
        with self.assertRaises(ValueError): guard.repair_options(data.replace(b'\n\n',b'\nIULinux::Guardian::NvidiaRepairApproval=review\n\n'))
