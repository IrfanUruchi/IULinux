import importlib.machinery
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'overlay/usr/lib/iulinux/iulinux-dialog-status'
loader = importlib.machinery.SourceFileLoader('dialog_status', str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
mod = importlib.util.module_from_spec(spec)
loader.exec_module(mod)


class TestDialogIntegration(unittest.TestCase):
    def test_user_override_wins(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            user = home / '.config/xdg-desktop-portal/portals.conf'
            user.parent.mkdir(parents=True)
            user.write_text('[preferred]\ndefault=gtk\n')
            system = home / 'system/xdg-desktop-portal/kde-portals.conf'
            system.parent.mkdir(parents=True)
            system.write_text('[preferred]\ndefault=kde\n')
            report = mod.portal_preference(mod.portal_candidates(
                {'XDG_CURRENT_DESKTOP': 'KDE', 'XDG_CONFIG_DIRS': str(home/'system')}, home))
            self.assertEqual(report['path'], str(user))
            self.assertEqual(report['preferences']['default'], 'gtk')

    def test_desktop_specific_precedes_generic_same_directory(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            parent = home / '.config/xdg-desktop-portal'
            parent.mkdir(parents=True)
            (parent/'portals.conf').write_text('[preferred]\ndefault=gtk\n')
            (parent/'kde-portals.conf').write_text('[preferred]\norg.freedesktop.impl.portal.FileChooser=kde\n')
            result = mod.portal_preference(mod.portal_candidates({'XDG_CURRENT_DESKTOP':'KDE'}, home))
            self.assertEqual(result['preferences']['org.freedesktop.impl.portal.FileChooser'], 'kde')
            self.assertIsNone(result['preferences']['default'])

    def test_bad_config_not_silently_replaced(self):
        with tempfile.TemporaryDirectory() as d:
            bad, good = Path(d)/'bad', Path(d)/'good'
            bad.write_text('malformed')
            good.write_text('[preferred]\ndefault=kde\n')
            report = mod.portal_preference([bad,good])
            self.assertEqual(report['path'], str(bad))
            self.assertTrue(report['error'])

    def test_missing_config(self):
        self.assertIsNone(mod.portal_preference([])['path'])

    def test_missing_executable(self):
        with patch.object(mod.subprocess, 'run', side_effect=FileNotFoundError('missing')):
            self.assertIsNone(mod.query(['/missing'])['exit_code'])

    def test_dependencies_and_mirrors(self):
        control = (ROOT/'packaging/iulinux-desktop/DEBIAN/control').read_text()
        depends = next(line for line in control.splitlines() if line.startswith('Depends: '))
        names = {x.strip() for x in depends.removeprefix('Depends: ').split(',')}
        self.assertTrue(set(mod.PACKAGES) <= names)
        for name in ('iulinux-dialog-status', 'iulinux-appearance-status'):
            a = ROOT/'overlay/usr/lib/iulinux'/name
            b = ROOT/'packaging/iulinux-desktop/rootfs/usr/lib/iulinux'/name
            self.assertEqual(a.read_bytes(), b.read_bytes())


if __name__ == '__main__':
    unittest.main()
