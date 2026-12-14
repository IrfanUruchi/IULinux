"""Read-only boot inventory tests using temporary filesystem fixtures."""
import importlib.machinery
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = ROOT/'packaging/iulinux-system/rootfs'
HELPER = SYSTEM/'usr/lib/iulinux/iulinux-boot-integrity'
loader = importlib.machinery.SourceFileLoader('boot_integrity',str(HELPER))
spec = importlib.util.spec_from_loader(loader.name,loader)
boot = importlib.util.module_from_spec(spec)
loader.exec_module(boot)

class TestBootIntegrity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.run = Mock(return_value=0)
        self.current = '7.0.0-43-generic'
        self.other = '7.0.0-44-generic'
        self.put('proc/self/mountinfo','21 20 8:1 / /boot/efi rw - vfat /dev/example rw\n')
        (self.root/'sys/firmware/efi').mkdir(parents=True)
        for name in ('shim','grub'):
            self.put('boot/efi/EFI/ubuntu/'+name+'x64.efi','binary fixture')
        for v in (self.current,self.other):
            self.put('boot/vmlinuz-'+v,'image')
            self.put('boot/initrd.img-'+v,'initramfs')
            self.put('lib/modules/'+v+'/modules.dep','dependency index')
        self.put('boot/grub/grub.cfg','\n'.join('linux /boot/vmlinuz-'+v+' root=UUID=fixture\ninitrd /boot/initrd.img-'+v for v in (self.current,self.other)))

    def put(self,rel,value):
        path=self.root/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(value)
        return path

    def report(self):
        return boot.inspect(self.root,self.current,'x86_64',self.run)

    def check(self,report,name):
        return next(x for x in report['checks'] if x['check']==name)

    def native_entry(self, secure=b'\x00', path='\\EFI\\iulinux\\grubx64.efi'):
        import struct
        base = self.root/'sys/firmware/efi/efivars'
        base.mkdir()
        guid = '-8be4df61-93ca-11d2-aa0d-00e098032b8c'
        def variable(name, value):
            (base/(name+guid)).write_bytes(b'\x07\0\0\0'+value)
        variable('BootCurrent', b'\0\0')
        raw = (path+'\0').encode('utf-16-le')
        nodes = struct.pack('<BBH',4,4,len(raw)+4)+raw+b'\x7f\xff\x04\0'
        variable('Boot0000',struct.pack('<IH',1,len(nodes))+'IULinux\0'.encode('utf-16-le')+nodes)
        if secure is not None:
            variable('SecureBoot',secure)
        self.put('boot/efi/EFI/iulinux/grubx64.efi','native GRUB fixture')

    def test_native_direct_grub_disabled_secure_boot(self):
        self.native_entry()
        report=self.report()
        self.assertEqual(report['result'],'artifacts-observed')
        self.assertEqual(self.check(report,'efi-grub')['status'],'observed')
        self.assertIn('not required',self.check(report,'efi-shim')['detail'])
        self.assertFalse(report['bootability_verified'])
        self.assertFalse(any('sbverify' in call.args[0][0] for call in self.run.call_args_list))

    def test_missing_selected_native_grub_not_hidden_by_ubuntu(self):
        self.native_entry()
        (self.root/'boot/efi/EFI/iulinux/grubx64.efi').unlink()
        self.assertEqual(self.check(self.report(),'efi-grub')['status'],'attention')

    def test_native_secure_boot_unknown_or_enabled(self):
        self.native_entry(b'\x01')
        self.assertEqual(self.check(self.report(),'efi-layout-security')['status'],'unknown')
        for p in (self.root/'sys/firmware/efi/efivars').glob('SecureBoot-*'):
            p.unlink()
        self.assertEqual(self.check(self.report(),'efi-layout-security')['status'],'unknown')

    def test_unsupported_current_path_not_replaced_with_other_layout(self):
        self.native_entry(path='\\EFI\\other\\loader.efi')
        self.assertEqual(self.check(self.report(),'efi-layout')['status'],'unknown')

    def test_malformed_current_option(self):
        self.native_entry()
        for p in (self.root/'sys/firmware/efi/efivars').glob('Boot0000-*'):
            p.write_bytes(b'\0'*5)
        self.assertEqual(self.check(self.report(),'efi-layout')['status'],'unknown')

    def test_complete_inventory_not_bootability(self):
        report=self.report()
        self.assertEqual(report['result'],'artifacts-observed')
        self.assertEqual(report['fallback_candidates'],[self.other])
        self.assertFalse(report['bootability_verified'])
        self.assertTrue(all(not k['known_good'] for k in report['kernels']))

    def test_missing_running_kernel(self):
        (self.root/('boot/vmlinuz-'+self.current)).unlink()
        self.assertEqual(self.check(self.report(),'running-kernel-artifacts')['status'],'attention')

    def test_bad_initramfs(self):
        self.run.side_effect=lambda argv: 1 if argv[0].endswith('lsinitramfs') else 0
        report=self.report()
        self.assertEqual(report['fallback_candidates'],[])
        self.assertEqual(self.check(report,'initramfs-list:'+self.current)['status'],'attention')

    def test_missing_tool_is_not_success(self):
        self.run.return_value=None
        report=self.report()
        self.assertEqual(self.check(report,'grub-syntax')['status'],'unknown')
        self.assertEqual(report['fallback_candidates'],[])

    def test_missing_module_index(self):
        (self.root/('lib/modules/'+self.other+'/modules.dep')).unlink()
        self.assertEqual(self.report()['fallback_candidates'],[])

    def test_stale_grub_references(self):
        self.put('boot/grub/grub.cfg','linux /boot/vmlinuz-'+self.other+'-different\ninitrd /boot/initrd.img-'+self.other+'-different\n')
        self.assertEqual(self.check(self.report(),'grub-references:'+self.other)['status'],'attention')

    def test_unmounted_esp_not_inspected(self):
        self.put('proc/self/mountinfo','21 20 8:1 / /boot rw - ext4 /dev/example rw\n')
        report=self.report()
        self.assertEqual(self.check(report,'esp-mount')['status'],'attention')
        self.assertFalse(any('sbverify' in call.args[0][0] for call in self.run.call_args_list))

    def test_missing_efi_binary(self):
        (self.root/'boot/efi/EFI/ubuntu/shimx64.efi').unlink()
        self.assertEqual(self.check(self.report(),'efi-shim')['status'],'attention')

    def test_missing_uefi_interface_not_bios_proof(self):
        (self.root/'sys/firmware/efi').rmdir()
        self.assertEqual(self.report()['boot_mode'],'not-established')

    def test_symlink_and_empty_artifacts(self):
        p=self.root/('boot/vmlinuz-'+self.current)
        p.unlink(); p.symlink_to(self.root/('boot/vmlinuz-'+self.other))
        self.assertEqual(self.check(self.report(),'kernel:'+self.current)['status'],'attention')
        self.put('boot/initrd.img-'+self.other,'')
        self.assertEqual(self.report()['fallback_candidates'],[])

    def test_package_ownership(self):
        self.assertTrue(HELPER.stat().st_mode & 0o100)
        for prefix in ('overlay','packaging/iulinux-desktop/rootfs'):
            self.assertFalse((ROOT/prefix/HELPER.relative_to(SYSTEM)).exists())
