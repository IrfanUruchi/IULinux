"""APT protocol and package protection tests. No real package transactions."""
import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SYSTEM = ROOT/'packaging/iulinux-system/rootfs'
GUARD = SYSTEM/'usr/lib/iulinux/iulinux-update-guardian'
CONF = SYSTEM/'etc/apt/apt.conf.d/98iulinux-update-guardian'
loader=importlib.machinery.SourceFileLoader('iulinux_update_guardian',str(GUARD))
spec=importlib.util.spec_from_loader(loader.name,loader)
guard=importlib.util.module_from_spec(spec)
sys.modules[loader.name]=guard
loader.exec_module(guard)


def payload(*rows):
    return ('VERSION 3\nAPT::Architecture=amd64\n\n'+''.join(r+'\n' for r in rows)).encode()


def remove(name, arch='amd64'):
    return f'{name} 1.0 {arch} none > - - none **REMOVE**'


def upgrade(name, old='1.0', new='2.0', direction='<'):
    return f'{name} {old} amd64 none {direction} {new} amd64 none /var/cache/apt/archives/{name}_{new}_amd64.deb'


class TestUpdateGuardian(unittest.TestCase):
    def test_protect_boot_stack_families(self):
        names=['grub-efi-amd64-signed','grub2-common','grub-pc','shim-signed',
               'linux-image-7.0.0-43-generic','linux-modules-extra-7.0.0-43-generic',
               'linux-generic','linux-generic-hwe-26.04','linux-firmware','linux-base',
               'initramfs-tools','intel-microcode','amd64-microcode','systemd','udev',
               'cryptsetup-initramfs','lvm2','dpkg','apt','iulinux-system','iulinux-desktop']
        blocked=guard.violations(guard.parse(payload(*(remove(n) for n in names))))
        self.assertEqual({x[0] for x in blocked},set(names))

    def test_normal_upgrades_allowed(self):
        self.assertEqual(guard.violations(guard.parse(payload(upgrade('shim-signed'),upgrade('linux-image-7.0.0-44-generic','-','2.0').replace('- amd64','- -',1),upgrade('iulinux-system')))),[])

    def test_protected_downgrade_rejected(self):
        actions=guard.parse(payload(upgrade('grub2-common','2.0','1.0','>')))
        self.assertEqual(guard.violations(actions),[('grub2-common','amd64','downgrade')])

    def test_ordinary_removal_allowed(self):
        self.assertEqual(guard.violations(guard.parse(payload(remove('example-app')))),[])

    def test_mixed_transaction_blocks_all_protected(self):
        rows=[remove('example-app'),upgrade('shim-signed'),remove('grub2-common'),remove('linux-image-7.0.0-43-generic')]
        self.assertEqual(len(guard.violations(guard.parse(payload(*rows)))),2)

    def test_reinstallation_does_not_excuse_removal(self):
        self.assertEqual(len(guard.violations(guard.parse(payload(remove('shim-signed'),upgrade('shim-signed'))))),1)

    def test_arch_and_configure(self):
        actions=guard.parse(payload(remove('grub-efi-arm64','arm64'),'shim-signed 1.0 amd64 no = 1.0 amd64 no **CONFIGURE**'))
        self.assertEqual(guard.violations(actions),[('grub-efi-arm64','arm64','removal')])

    def test_malformed_protocol_fails_closed(self):
        for invalid in (b'',b'VERSION 2\n\n',b'VERSION 3\n',b'VERSION 3\ninvalid\n\n',payload('bad record'),payload('shim-signed 1.0 amd64 none > - - none **PURGE**'),payload('shim-signed 1.0 amd64 none > - - none **REMOVE**').rstrip(b'\n'),payload('shim-signed 1.0 amd64 none > - - none **REMOVE**\0')):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError): guard.parse(invalid)

    def test_noop_protocol_valid(self):
        self.assertEqual(guard.parse(payload()),[])

    def test_cli_exit_status_and_no_config_leak(self):
        for rows,expected in (([remove('grub2-common')],1),([remove('example-app')],0)):
            data=payload(*rows).replace(b'APT::Architecture=amd64',b'Private::Token=SECRET_SENTINEL')
            result=subprocess.run([sys.executable,'-I',str(GUARD)],input=data,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,expected)
            self.assertNotIn(b'SECRET_SENTINEL',result.stderr+result.stdout)

    def test_package_conffile_and_hook_version(self):
        self.assertTrue(GUARD.stat().st_mode & 0o100)
        self.assertIn('/etc/apt/apt.conf.d/98iulinux-update-guardian',(ROOT/'packaging/iulinux-system/DEBIAN/conffiles').read_text().splitlines())
        self.assertIn('::Version "3";',CONF.read_text())
        self.assertIn('::InfoFD "0";',CONF.read_text())
        for path in (GUARD,CONF):
            rel=path.relative_to(SYSTEM)
            self.assertFalse((ROOT/'overlay'/rel).exists())
            self.assertFalse((ROOT/'packaging/iulinux-desktop/rootfs'/rel).exists())
