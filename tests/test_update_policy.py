"""Offline APT policy tests. No package installations or host policy writes."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'overlay/usr/lib/iulinux'
loader = importlib.machinery.SourceFileLoader('update_policy', str(BASE / 'iulinux-update-policy'))
spec = importlib.util.spec_from_loader(loader.name, loader)
policy = importlib.util.module_from_spec(spec)
loader.exec_module(policy)


def fake_values(mode='security', codename='resolute'):
    values = {k.lower(): [v] for k, v in policy.settings(mode).items()}
    values['unattended-upgrade::allowed-origins'] = ['']
    values['unattended-upgrade::allowed-origins::'] = policy.origins(codename)
    return values


class TestUpdatePolicy(unittest.TestCase):
    def test_preinst_default_and_preservation(self):
        path = ROOT/'packaging/iulinux-desktop/DEBIAN/preinst'
        loader = importlib.machinery.SourceFileLoader('update_preinst', str(path))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        pre = importlib.util.module_from_spec(spec)
        loader.exec_module(pre)
        self.assertEqual(pre.render('manual', 'resolute'), policy.render('manual', 'resolute'))
        self.assertTrue(pre.eligible({}))
        self.assertTrue(pre.eligible({'apt::periodic::update-package-lists': ['1']}))
        for values in ({'apt::periodic::unattended-upgrade': ['1']},
                       {'apt::periodic::unattended-upgrade': ['0']},
                       {'apt::periodic::enable': ['0']},
                       {'unattended-upgrade::allowed-origins::': ['Custom:stable']}):
            self.assertFalse(pre.eligible(values), values)
        from types import SimpleNamespace
        for status, expected in [('install ok unpacked\t', True),
                                 ('install ok installed\t', False),
                                 ('install ok unpacked\t2.12', False),
                                 ('deinstall ok config-files\t', False)]:
            with patch.object(pre.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout=status)):
                self.assertEqual(pre.dependency_state(), expected)

    def test_exact_security_origins(self):
        self.assertEqual(policy.origins('resolute'), ['Ubuntu:resolute-security', 'UbuntuESMApps:resolute-apps-security', 'UbuntuESM:resolute-infra-security'])
        for mode in ('manual', 'security'):
            self.assertTrue(policy.effective_matches(fake_values(mode), mode, 'resolute'))

    def test_guards_and_manual_mode(self):
        cfg = policy.settings('manual')
        self.assertEqual(cfg['APT::Periodic::Unattended-Upgrade'], '0')
        self.assertEqual(cfg['APT::Periodic::Update-Package-Lists'], '1')
        for key in ('Automatic-Reboot', 'Remove-Unused-Dependencies', 'Remove-New-Unused-Dependencies', 'Remove-Unused-Kernel-Packages', 'InstallOnShutdown', 'AutoFixInterruptedDpkg'):
            self.assertEqual(cfg[policy.PREFIX + key], 'false')
        self.assertEqual(cfg[policy.PREFIX + 'OnlyOnACPower'], 'true')
        self.assertEqual(cfg[policy.PREFIX + 'MinBatteryLevel'], 'ac-only')
        self.assertEqual(cfg[policy.PREFIX + 'Skip-Updates-On-Metered-Connections'], 'true')

    def test_bad_inputs(self):
        for mode, code in [('anything', 'resolute'), ('security', 'bad";'), ('security', '')]:
            with self.assertRaises(ValueError):
                policy.render(mode, code)

    def test_extra_origin_or_override_blocks(self):
        for key, val in [('unattended-upgrade::origins-pattern::', ['origin=Other']),
                         ('unattended-upgrade::automatic-reboot', ['true']),
                         ('unattended-upgrade::allowed-origins::', policy.origins('resolute') + ['Other:stable']),
                         ('unattended-upgrade::allowed-origins::named', ['Other:stable']),
                         ('apt::periodic::enable', ['0'])]:
            values = fake_values(); values[key] = val
            self.assertFalse(policy.effective_matches(values, 'security', 'resolute'))

    def test_unmanaged_and_external_distinct(self):
        self.assertEqual(policy.managed_mode(None, 'resolute'), 'unmanaged')
        self.assertEqual(policy.managed_mode(b'other configuration', 'resolute'), 'external')
        self.assertEqual(policy.managed_mode(policy.render('manual','resolute'), 'resolute'), 'manual')

    def test_unsafe_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'policy'; p.symlink_to('/etc/passwd')
            with self.assertRaises(ValueError):
                policy.read_fragment(p)

    def test_no_unprivileged_writes(self):
        with patch.object(policy.os, 'geteuid', return_value=1000), patch.object(policy, 'atomic_write') as writer:
            with self.assertRaises(ValueError):
                policy.configure('security')
            writer.assert_not_called()

    def test_report_does_not_claim_active_schedule(self):
        with patch.object(policy, 'release', return_value='resolute'), patch.object(policy, 'read_fragment', return_value=policy.render('security','resolute')), patch.object(policy, 'apt_values', return_value=fake_values()), patch.object(policy, 'unit_state', return_value={'LoadState':'loaded','ActiveState':'inactive'}), patch.object(policy.os, 'access', return_value=True):
            report = policy.report()
        self.assertTrue(report['effective_matches'])
        self.assertFalse(report['scheduler_ready'])
        self.assertTrue(report['error'])

    def test_real_apt_config_parser_isolated(self):
        if not Path('/usr/bin/apt-config').is_file():
            self.skipTest('apt-config unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); parts = root/'parts'; parts.mkdir()
            (root/'bootstrap').write_text(f'Dir::Etc::parts "{parts}";\nDir::Etc::main "{root}/main";\n')
            (parts/'50existing').write_text('Unattended-Upgrade::Allowed-Origins { "Other:stable"; };\nUnattended-Upgrade::Origins-Pattern { "origin=Other"; };\n')
            for mode in ('manual', 'security'):
                (parts/'99-iulinux-update-policy').write_bytes(policy.render(mode,'resolute'))
                output = subprocess.check_output(['/usr/bin/apt-config','dump'], env={**policy.ENV,'APT_CONFIG':str(root/'bootstrap')}, text=True)
                self.assertTrue(policy.effective_matches(policy.parse_dump(output),mode,'resolute'),output)

    def test_insecure_apt_override_blocks(self):
        values = fake_values()
        values['apt::get::allowunauthenticated'] = ['true']
        self.assertFalse(policy.effective_matches(values, 'security', 'resolute'))

    def test_configuration_rollback_and_busy_gate(self):
        # Replace all file I/O with a temporary, simulated protected directory.
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'fragment'
            old = policy.render('manual', 'resolute')
            target.write_bytes(old)
            from types import SimpleNamespace
            with patch.object(policy, 'CONFIG', target), patch.object(policy.os, 'geteuid', return_value=0), patch.object(policy, 'release', return_value='resolute'), patch.object(policy.os, 'access', return_value=True), patch.object(policy.os, 'fstat', return_value=SimpleNamespace(st_uid=0, st_mode=0o755)), patch.object(policy, 'read_fragment', side_effect=lambda p: p.read_bytes() if p.exists() else None):
                with patch.object(policy, 'unit_state', return_value={'LoadState':'loaded','ActiveState':'active'}):
                    with self.assertRaises(ValueError):
                        policy.configure('security')
                    self.assertEqual(target.read_bytes(),old)
                with patch.object(policy, 'unit_state', return_value={'LoadState':'loaded','ActiveState':'inactive'}), patch.object(policy, 'apt_values', return_value=fake_values('manual')):
                    with self.assertRaises(ValueError):
                        policy.configure('security')
                    self.assertEqual(target.read_bytes(),old)
                    target.unlink()
                    with self.assertRaises(ValueError):
                        policy.configure('security')
                    self.assertFalse(target.exists())
                with patch.object(policy, 'unit_state', return_value={'LoadState':'loaded','ActiveState':'inactive'}), patch.object(policy, 'apt_values', return_value=fake_values('security')):
                    policy.configure('security')
                    self.assertEqual(target.read_bytes(),policy.render('security','resolute'))

    def test_package_copies_match(self):
        package = ROOT/'packaging/iulinux-desktop/rootfs'
        for name in ('usr/lib/iulinux/iulinux-update-policy','usr/lib/iulinux/settings/main.py','usr/lib/iulinux/settings/pages/AppsUpdatesPage.qml','usr/share/polkit-1/actions/com.iulinux.update-policy.policy'):
            assert_contract(self, ROOT, name)
