#!/usr/bin/env python3
"""Read-only source/deployed desktop parity, with explicit fresh-image initialization."""
import argparse
import importlib.machinery
import importlib.util
import os
import re
from pathlib import Path
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET

PROJECT = Path(__file__).resolve().parent.parent
PKG = 'packaging/iulinux-desktop'
LIB = 'usr/lib/iulinux/'
POLKIT = 'usr/share/polkit-1/actions/'
EXEC = tuple(LIB + x for x in (
    'iulinux-power-automation', 'iulinux-power-automation-configure',
    'iulinux-processor-power-status', 'iulinux-processor-power-policy',
    'iulinux-processor-power-control',
    'iulinux-update-policy', 'iulinux-display-status', 'iulinux-dialog-status',
    'iulinux-appearance-status', 'iulinux-gpu-health', 'iulinux-gpu-inventory',
    'iulinux-graphics-status', 'iulinux-performance-status', 'iulinux-graphics-switch',
    'iulinux-graphics-apply-pending', 'iulinux-display-gpu', 'iulinux-system-health',
)) + ('usr/bin/iulinux-settings', 'usr/bin/iulinux-app-store')
POLICIES = {
    POLKIT + 'com.iulinux.' + name + '.policy': (action, '/' + LIB + helper)
    for name, action, helper in (
        ('graphics', 'com.iulinux.graphics.switch', 'iulinux-graphics-switch'),
        ('processor-power', 'com.iulinux.processor-power.control', 'iulinux-processor-power-control'),
        ('power-automation', 'com.iulinux.power-automation.configure', 'iulinux-power-automation-configure'),
        ('update-policy', 'com.iulinux.update-policy.configure', 'iulinux-update-policy'),
    )
}
UNITS = {
    'usr/lib/systemd/system/iulinux-power-automation.service':
        'ExecStart=/' + LIB + 'iulinux-power-automation daemon',
    'usr/lib/systemd/system/iulinux-graphics-transition.service':
        'ExecStop=/' + LIB + 'iulinux-graphics-apply-pending',
}
GENERATOR = 'usr/lib/systemd/user-environment-generators/65-iulinux-display-gpu'
REQUIRED = set(EXEC) | set(POLICIES) | set(UNITS) | {
    GENERATOR, 'etc/iulinux/power-automation.json',
    'etc/xdg/autostart/iulinux-display-power.desktop',
    'etc/sddm.conf.d/30-iulinux-wayland.conf',
    'usr/share/iulinux/processor-power/policies.json',
    'usr/share/applications/com.iulinux.Settings.desktop',
    'usr/share/applications/com.iulinux.AppStore.desktop',
    'usr/share/plasma/look-and-feel/com.iulinux.desktop/contents/layouts/org.kde.plasma.desktop-layout.js',
} | {LIB + p for p in (
    'settings/main.py', 'settings/Main.qml', 'settings/appearance_backup.py', 'settings/pages/AppearanceBackupPage.qml', 'settings/pages/PowerBatteryPage.qml',
    'settings/pages/AppsUpdatesPage.qml', 'settings/pages/DisplayPage.qml',
    'settings/pages/PerformancePage.qml', 'settings/pages/SystemHealthPage.qml', 'appstore/main.py', 'appstore/Main.qml',
    'appstore/packagekit_apply.py', 'appstore/packagekit_preview.py',
)}
PACKAGE_ONLY_PREFIXES = (LIB + 'settings/', LIB + 'appstore/')
PACKAGE_ONLY = {
    'etc/iulinux/power-automation.json',
    'etc/sddm.conf.d/30-iulinux-wayland.conf',
    'usr/bin/iulinux-app-store',
    'usr/bin/iulinux-settings',
    'usr/lib/iulinux/appstore/Main.qml',
    'usr/lib/iulinux/appstore/catalog.py',
    'usr/lib/iulinux/appstore/main.py',
    'usr/lib/iulinux/appstore/packagekit_apply.py',
    'usr/lib/iulinux/appstore/packagekit_client.py',
    'usr/lib/iulinux/appstore/packagekit_preview.py',
    'usr/lib/iulinux/appstore/transaction_eligibility.py',
    'usr/lib/iulinux/settings/Main.qml',
    'usr/lib/iulinux/settings/appearance_backup.py',
    'usr/lib/iulinux/settings/dock_migration.py',
    'usr/lib/iulinux/settings/components/DockMigrationControls.qml',
    'usr/lib/iulinux/settings/components/CategoryCard.qml',
    'usr/lib/iulinux/settings/components/DisclosureSection.qml',
    'usr/lib/iulinux/settings/components/ModeSelector.qml',
    'usr/lib/iulinux/settings/components/ProfileCard.qml',
    'usr/lib/iulinux/settings/components/SettingsPage.qml',
    'usr/lib/iulinux/settings/components/SettingsRow.qml',
    'usr/lib/iulinux/settings/components/SettingsSection.qml',
    'usr/lib/iulinux/settings/components/StatusMetric.qml',
    'usr/lib/iulinux/settings/main.py',
    'usr/lib/iulinux/settings/pages/AboutPage.qml',
    'usr/lib/iulinux/settings/pages/AppearanceBackupPage.qml',
    'usr/lib/iulinux/settings/pages/AppearanceDesktopPage.qml',
    'usr/lib/iulinux/settings/pages/AppsUpdatesPage.qml',
    'usr/lib/iulinux/settings/pages/AudioPage.qml',
    'usr/lib/iulinux/settings/pages/DisplayPage.qml',
    'usr/lib/iulinux/settings/pages/IULinuxProgressBar.qml',
    'usr/lib/iulinux/settings/pages/InputPage.qml',
    'usr/lib/iulinux/settings/pages/NetworkBluetoothPage.qml',
    'usr/lib/iulinux/settings/pages/OverviewPage.qml',
    'usr/lib/iulinux/settings/pages/PerformancePage.qml',
    'usr/lib/iulinux/settings/pages/PowerBatteryPage.qml',
    'usr/lib/iulinux/settings/pages/ProfilesPage.qml',
    'usr/lib/iulinux/settings/pages/SecurityPage.qml',
    'usr/lib/iulinux/settings/pages/StoragePage.qml',
    'usr/lib/iulinux/settings/pages/SystemHealthPage.qml',
    'usr/share/applications/com.iulinux.AppStore.desktop',
    'usr/share/applications/com.iulinux.Settings.desktop',
}
SYSTEM_PKG = 'packaging/iulinux-system'
SYSTEM_FIRMWARE = LIB + 'iulinux-firmware-status'
SYSTEM_RECOVERY = {LIB + 'iulinux-boot-recovery', 'etc/apt/apt.conf.d/99iulinux-boot-recovery'}
CONFFILES = {'etc/iulinux/power-automation.json', 'etc/sddm.conf.d/30-iulinux-wayland.conf'}


def package_only(rel):
    return rel in PACKAGE_ONLY or rel.startswith(PACKAGE_ONLY_PREFIXES)


DEPENDENCIES = {'fwupd', 'plasma-discover', 'plasma-discover-backend-fwupd',
                'unattended-upgrades', 'kscreen', 'packagekit', 'plasma-integration',
                'kde-style-breeze', 'xdg-desktop-portal-kde', 'pkexec', 'python3'}


def entries(base):
    return {p.relative_to(base).as_posix() for p in base.rglob('*')
            if (p.is_file() or p.is_symlink()) and '__pycache__' not in p.parts
            and p.suffix not in ('.pyc', '.pyo') and p.name != '.gitkeep'}


def compare(a, b, rel, errors, deployed=False):
    try:
        sa, sb = a.lstat(), b.lstat()
        if stat.S_IFMT(sa.st_mode) != stat.S_IFMT(sb.st_mode):
            raise ValueError('different file types')
        if stat.S_ISLNK(sa.st_mode):
            if os.readlink(a) != os.readlink(b):
                raise ValueError('different symbolic-link targets')
        elif stat.S_ISREG(sa.st_mode):
            if a.read_bytes() != b.read_bytes():
                raise ValueError('different file contents')
            if (sa.st_mode & 0o111) != (sb.st_mode & 0o111):
                raise ValueError('different execute permissions')
            if rel in EXEC and not (sb.st_mode & 0o100):
                raise ValueError('required executable is not executable')
            if deployed and (sb.st_mode & 0o022 or sb.st_mode & 0o7000):
                raise ValueError('unsafe deployed mode')
        else:
            raise ValueError('unsupported file type')
        if deployed and (sb.st_uid != 0 or sb.st_gid != 0):
            raise ValueError('deployed file is not root-owned')
    except (OSError, ValueError) as exc:
        errors.append(f'{rel}: {exc}')


def mandatory_dependencies(control, field):
    """Read unconditional package names from a control relationship field."""
    values = []
    active = False
    for line in control.splitlines():
        if line.startswith((' ', '\t')):
            if active:
                values[-1] += ' ' + line.strip()
            continue
        if not line.strip():
            break
        key, sep, value = line.partition(':')
        active = bool(sep and key.lower() == field.lower())
        if active:
            values.append(value.strip())
    if len(values) != 1:
        return set()
    names = set()
    for part in values[0].split(','):
        # No alternatives, architecture restrictions, or conditional profiles
        # satisfy this deliberately narrow mandatory dependency contract.
        match = re.fullmatch(r'([a-z0-9][a-z0-9+.-]+)(?:\s*\(\s*(?:<<|<=|=|>=|>>)\s*[^\s()|,]+\s*\))?', part.strip())
        if match:
            names.add(match.group(1))
    return names


def audit(project, rootfs=None):
    errors = []
    overlay, package = project / 'overlay', project / PKG / 'rootfs'
    if not overlay.is_dir() or not package.is_dir():
        return ['overlay or desktop package payload missing']
    oe, pe = entries(overlay), entries(package)
    firmware = project / SYSTEM_PKG / 'rootfs' / SYSTEM_FIRMWARE
    if SYSTEM_FIRMWARE in oe or SYSTEM_FIRMWARE in pe:
        errors.append(f'{SYSTEM_FIRMWARE}: must be owned only by iulinux-system')
    if not firmware.is_file() or firmware.is_symlink() or not firmware.stat().st_mode & 0o100:
        errors.append(f'{SYSTEM_FIRMWARE}: missing or non-executable system payload')
    for rel in sorted(SYSTEM_RECOVERY):
        src = project / SYSTEM_PKG / 'rootfs' / rel
        if rel in oe or rel in pe:
            errors.append(f'{rel}: must be owned only by iulinux-system')
        if not src.is_file() or src.is_symlink() or (rel.startswith(LIB) and not src.stat().st_mode & 0o100):
            errors.append(f'{rel}: missing or invalid system recovery payload')
    try:
        recovery_conf = '/etc/apt/apt.conf.d/99iulinux-boot-recovery'
        if recovery_conf not in (project / SYSTEM_PKG / 'DEBIAN/conffiles').read_text().splitlines():
            errors.append('system boot recovery: missing conffile declaration')
        system_control = (project / SYSTEM_PKG / 'DEBIAN/control').read_text()
        system_version = next(line[9:] for line in system_control.splitlines() if line.startswith('Version: '))
        if not all(field + ': iulinux-desktop (<< 0.1~alpha1-27)' in system_control.splitlines()
                   for field in ('Breaks', 'Replaces')):
            errors.append('system firmware migration: missing versioned Breaks/Replaces')
        if rootfs is not None:
            compare(firmware, rootfs / SYSTEM_FIRMWARE, SYSTEM_FIRMWARE, errors, deployed=True)
            if not (rootfs / SYSTEM_FIRMWARE).stat().st_mode & 0o100:
                errors.append('deployed firmware helper is not executable')
            db = ['dpkg-query', '--admindir=' + str(rootfs / 'var/lib/dpkg')]
            result = subprocess.run(db + ['-S', '/' + SYSTEM_FIRMWARE], capture_output=True, text=True, timeout=10, check=True)
            if result.stdout.strip() != 'iulinux-system: /' + SYSTEM_FIRMWARE:
                errors.append('rootfs firmware helper ownership mismatch')
            for rel in sorted(SYSTEM_RECOVERY):
                compare(project / SYSTEM_PKG / 'rootfs' / rel, rootfs / rel, rel, errors, deployed=True)
                result = subprocess.run(db + ['-S', '/' + rel], capture_output=True, text=True, timeout=10, check=True)
                if result.stdout.strip() != 'iulinux-system: /' + rel:
                    errors.append(f'{rel}: rootfs ownership mismatch')
            result = subprocess.run(db + ['-W', '-f=${Status}\n${Version}', 'iulinux-system'], capture_output=True, text=True, timeout=10, check=True)
            if result.stdout != 'install ok installed\n' + system_version:
                errors.append('rootfs system package version or status mismatch')
    except (OSError, StopIteration, subprocess.SubprocessError) as exc:
        errors.append(f'system firmware deployment: {exc}')
    # Do not assume overlay-only branding or package-only payload is drift.
    paths = REQUIRED | PACKAGE_ONLY | (oe & pe) | {rel for rel in pe if package_only(rel)}
    for rel in sorted(oe):
        if package_only(rel):
            errors.append(f'{rel}: package-owned file must not appear in overlay')
    for prefix in PACKAGE_ONLY_PREFIXES:
        directory = overlay / prefix
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            errors.append(f'{prefix}: unsafe overlay path')
    for rel in sorted(paths):
        if package_only(rel):
            if rel not in pe:
                errors.append(f'{rel}: missing from desktop package')
                continue
            compare(package / rel, package / rel, rel, errors)
            if not (package / rel).is_file() or (package / rel).is_symlink():
                errors.append(f'{rel}: expected regular package file')
            if rootfs is not None:
                compare(package / rel, rootfs / rel, rel, errors, deployed=True)
            continue
        if rel not in oe or rel not in pe:
            errors.append(f'{rel}: missing from ' + ('overlay' if rel not in oe else 'desktop package'))
            continue
        compare(overlay / rel, package / rel, rel, errors)
        if rootfs is not None:
            compare(overlay / rel, rootfs / rel, rel, errors, deployed=True)
    for rel, (action_id, target) in POLICIES.items():
        try:
            action = ET.parse(overlay / rel).find(f"action[@id='{action_id}']")
            if action is None or action.findtext("annotate[@key='org.freedesktop.policykit.exec.path']") != target:
                raise ValueError('unexpected polkit action or executable')
            if any(action.findtext('defaults/' + x) != 'no' for x in ('allow_any', 'allow_inactive')):
                raise ValueError('unexpected inactive authorization')
            if action.findtext('defaults/allow_active') not in ('auth_admin', 'auth_admin_keep'):
                raise ValueError('administrator authorization required')
        except (OSError, ValueError, ET.ParseError) as exc:
            errors.append(f'{rel}: {exc}')
    for rel, command in UNITS.items():
        try:
            if command not in (overlay / rel).read_text().splitlines():
                errors.append(f'{rel}: expected service command missing')
        except OSError as exc:
            errors.append(f'{rel}: {exc}')
    try:
        if os.readlink(overlay / GENERATOR) != '/' + LIB + 'iulinux-display-gpu':
            errors.append('unexpected display environment generator target')
    except OSError as exc:
        errors.append(f'generator: {exc}')
    try:
        control = (project / PKG / 'DEBIAN/control').read_text()
        depends = mandatory_dependencies(control, 'Depends')
        predepends = mandatory_dependencies(control, 'Pre-Depends')
        for name in sorted(DEPENDENCIES - (depends | predepends)):
            errors.append(f'Depends/Pre-Depends: required package missing: {name}')
        # The Python maintainer script runs before ordinary dependencies
        # are guaranteed to be configured. Do not accept an alternative.
        if 'python3' not in predepends:
            errors.append('Pre-Depends: python3 required for preinst')
        preinst = project / PKG / 'DEBIAN/preinst'
        if not preinst.is_file() or preinst.is_symlink() or not preinst.stat().st_mode & 0o100:
            errors.append('preinst missing or not executable')
        conffiles = (project / PKG / 'DEBIAN/conffiles').read_text().splitlines()
        for rel in sorted(CONFFILES):
            if '/' + rel not in conffiles:
                errors.append(f'conffiles: /{rel} missing')
        for rel in conffiles:
            if not rel.startswith('/etc/') or rel.removeprefix('/') not in pe:
                errors.append(f'conffiles: invalid package configuration path: {rel}')
        version = next(line[9:] for line in control.splitlines() if line.startswith('Version: '))
        if not (project / PKG / 'DEBIAN/postinst').stat().st_mode & 0o100:
            errors.append('postinst is not executable')
    except (OSError, StopIteration) as exc:
        errors.append(f'package metadata: {exc}')
    if rootfs is not None:
        try:
            db = ['dpkg-query', '--admindir=' + str(rootfs / 'var/lib/dpkg')]
            result = subprocess.run(db + ['-W', '-f=${Status}\n${Version}', 'iulinux-desktop'],
                                    capture_output=True, text=True, timeout=10, check=True)
            if result.stdout != 'install ok installed\n' + version:
                errors.append('rootfs desktop package version or status mismatch')
            for rel in sorted(path for path in paths if package_only(path)):
                result = subprocess.run(db + ['-S', '/' + rel], capture_output=True,
                                        text=True, timeout=10, check=False)
                if result.returncode or result.stdout.strip() != 'iulinux-desktop: /' + rel:
                    errors.append(f'{rel}: rootfs dpkg ownership is not exclusively iulinux-desktop')
        except (OSError, subprocess.SubprocessError, UnboundLocalError) as exc:
            errors.append(f'rootfs desktop ownership: {exc}')
        for name in sorted(DEPENDENCIES):
            try:
                result = subprocess.run(['dpkg-query', '--admindir=' + str(rootfs / 'var/lib/dpkg'),
                                         '-W', '-f=${Status}', name], capture_output=True,
                                        text=True, timeout=10, check=False)
                if result.returncode or result.stdout != 'install ok installed':
                    errors.append(f'rootfs package not fully installed: {name}')
            except (OSError, subprocess.SubprocessError) as exc:
                errors.append(f'rootfs package database: {exc}')
                break
    return errors


def initialize_manual(project, rootfs):
    """Only called after a clean image build, never by package upgrades."""
    if os.geteuid() != 0 or rootfs != (project / 'build/rootfs').resolve() or rootfs == Path('/'):
        raise ValueError('fresh-image initialization requires the canonical build/rootfs and root')
    for relative in ('etc', 'etc/apt', 'etc/apt/apt.conf.d'):
        path = rootfs / relative
        if path.is_symlink() or not path.is_dir():
            raise ValueError(f'unsafe image configuration directory: {relative}')
    release = {}
    for line in (rootfs / 'usr/lib/os-release').read_text().splitlines():
        key, sep, value = line.partition('=')
        if sep:
            release[key] = value.strip('"\'')
    if release.get('ID') != 'iulinux':
        raise ValueError('image is not identified as IULinux')
    loader = importlib.machinery.SourceFileLoader('update_policy', str(project / 'overlay' / LIB / 'iulinux-update-policy'))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    data = module.render('manual', release.get('UBUNTU_CODENAME', ''))
    path = rootfs / 'etc/apt/apt.conf.d/99-iulinux-update-policy'
    # Resolve the host tool using only system directories.
    from shutil import which
    system_path = '/usr/sbin:/usr/bin:/sbin:/bin'
    chroot = which('chroot', path=system_path)
    if chroot is None:
        raise FileNotFoundError('chroot not found in system directories')
    # Retry failed verification without replacing an existing policy.
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    except FileExistsError:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or
                    info.st_gid != 0 or stat.S_IMODE(info.st_mode) != 0o644 or
                    stream.read(len(data) + 1) != data):
                raise FileExistsError('existing image policy differs or has unsafe ownership/mode')
    else:
        with os.fdopen(fd, 'wb') as stream:
            os.fchmod(stream.fileno(), 0o644)
            stream.write(data)
    result = subprocess.run([chroot, str(rootfs), '/usr/bin/apt-config', 'dump'],
                            env={'PATH': system_path, 'LC_ALL': 'C'},
                            capture_output=True, text=True, timeout=15, check=True)
    if not module.effective_matches(module.parse_dump(result.stdout), 'manual', release['UBUNTU_CODENAME']):
        raise ValueError('effective image APT policy differs from manual policy; inspect configuration')
    print('[PASS] Fresh image uses manual installation policy')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rootfs', action='store_true', help='also check the canonical build/rootfs')
    parser.add_argument('--initialize-manual', action='store_true', help='fresh image only; create, never replace, the manual update fragment')
    args = parser.parse_args()
    rootfs = PROJECT / 'build/rootfs'
    if (args.rootfs or args.initialize_manual) and (rootfs.is_symlink() or not rootfs.is_dir()):
        parser.error('canonical build/rootfs missing or symlinked')
    errors = audit(PROJECT, rootfs if args.rootfs or args.initialize_manual else None)
    if errors:
        for error in errors:
            print('[FAIL]', error, file=sys.stderr)
        return 1
    if args.initialize_manual:
        try:
            initialize_manual(PROJECT, rootfs.resolve())
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print('[FAIL]', exc, file=sys.stderr)
            return 1
    print('[PASS] Desktop deployment parity' + (' (including rootfs)' if args.rootfs or args.initialize_manual else ' (source only)'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
