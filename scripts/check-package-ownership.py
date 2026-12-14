#!/usr/bin/env python3
"""Read-only release gate: package-owned files must never be overlaid.

The package sources may retain identical legacy mirrors for source tests.
Generate anchored rsync exclusions from the actual package inventory, never
from a hard-coded list. Rootfs checks are for a build image, not live upgrades.
"""
import argparse
from pathlib import Path
import os
import re
import stat
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
CORE = {'iulinux-system', 'iulinux-desktop'}
# No wildcard, escape or line delimiters in rsync/dpkg-query path arguments.
UNSAFE_PATH = re.compile(r'[\r\n\x00*?\[\]\\]')


def files(root):
    """Enumerate leaves without following symlinked directories."""
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f'missing or symlinked payload: {root}')
    found = {}
    def fail_walk(exc):
        raise exc
    for directory, dirs, names in os.walk(root, followlinks=False, onerror=fail_walk):
        base = Path(directory)
        for name in list(dirs):
            if name == '__pycache__':
                dirs.remove(name)
            elif (base / name).is_symlink():
                dirs.remove(name)
                names.append(name)
        for name in names:
            if name == '.gitkeep' or name.endswith(('.pyc', '.pyo')):
                continue
            path = base / name
            rel = path.relative_to(root).as_posix()
            mode = path.lstat().st_mode
            if UNSAFE_PATH.search(rel) or not (stat.S_ISREG(mode) or stat.S_ISLNK(mode)):
                raise ValueError(f'unsupported payload path or type: {path}')
            found[rel] = path
    return found


def metadata(control):
    fields = {}
    for line in control.read_text().splitlines():
        if not line or line[0].isspace():
            continue
        key, sep, val = line.partition(':')
        if not sep or key in fields:
            raise ValueError(f'invalid control file: {control}')
        fields[key] = val.strip()
    name, version = fields['Package'], fields['Version']
    if not re.fullmatch(r'[a-z0-9][a-z0-9+.-]+', name) or not version:
        raise ValueError(f'invalid package identity: {control}')
    return name, version


def equivalent(a, b, deployed=False):
    sa, sb = a.lstat(), b.lstat()
    if stat.S_IFMT(sa.st_mode) != stat.S_IFMT(sb.st_mode):
        return False
    if deployed and (sb.st_uid != 0 or sb.st_gid != 0):
        return False
    if stat.S_ISLNK(sa.st_mode):
        return os.readlink(a) == os.readlink(b)
    if not stat.S_ISREG(sa.st_mode):
        return False
    if (sa.st_mode & 0o111) != (sb.st_mode & 0o111):
        return False
    if deployed and sb.st_mode & 0o7022:
        return False
    return a.read_bytes() == b.read_bytes()


def ancestor_conflicts(a, b):
    for rel in sorted(a):
        for parent in Path(rel).parents:
            if parent.as_posix() in b:
                raise ValueError(f'file/directory collision: {parent} and {rel}')


def inventory(project):
    overlay = files(project / 'overlay')
    owners, versions = {}, {}
    for control in sorted((project / 'packaging').glob('*/DEBIAN/control')):
        package, version = metadata(control)
        if package in versions or package != control.parent.parent.name:
            raise ValueError(f'duplicate or mismatched package: {package}')
        versions[package] = version
        root = control.parent.parent / 'rootfs'
        # The repository package is generated from a URI template at build time.
        # Its generated source-list path must never be supplied by the overlay.
        if package == 'iulinux-repository' and not root.exists() and not root.is_symlink():
            if not (control.parent.parent / 'templates/iulinux.sources').is_file():
                raise ValueError('repository source template missing')
            payload = {}
        else:
            payload = files(root)
        if package == 'iulinux-repository':
            generated = 'etc/apt/sources.list.d/iulinux.sources'
            if generated in overlay or generated in owners:
                raise ValueError('generated repository source has competing ownership')
        for rel, path in payload.items():
            if rel in owners:
                raise ValueError(f'package ownership collision: {rel} ({owners[rel][0]}, {package})')
            owners[rel] = package, path
        conf = control.parent / 'conffiles'
        if conf.exists():
            declared = conf.read_text().splitlines()
            if len(declared) != len(set(declared)):
                raise ValueError(f'duplicate conffile: {package}')
            for rel in declared:
                if package == 'iulinux-repository' and rel == '/etc/apt/sources.list.d/iulinux.sources' and (control.parent.parent / 'templates/iulinux.sources').is_file():
                    continue
                if not rel.startswith('/etc/') or rel[1:] not in payload or payload[rel[1:]].is_symlink():
                    raise ValueError(f'invalid conffile: {package}: {rel}')
    if 'iulinux-repository' in versions and 'etc/apt/sources.list.d/iulinux.sources' in owners and owners['etc/apt/sources.list.d/iulinux.sources'][0] != 'iulinux-repository':
        raise ValueError('generated repository source has competing ownership')
    if not CORE <= versions.keys():
        raise ValueError('core package controls missing')
    # The historical profiles tree may be retained for development tests,
    # but it must never silently diverge from the package-managed catalog.
    legacy = project / 'profiles'
    canonical = project / 'packaging/iulinux-desktop/rootfs/usr/share/iulinux/profiles'
    if legacy.exists() or legacy.is_symlink():
        left, right = files(legacy), files(canonical)
        differences = sorted(set(left) ^ set(right))
        differences.extend(rel for rel in sorted(set(left) & set(right))
                           if not equivalent(left[rel], right[rel]))
        if differences:
            raise ValueError('legacy profile mirror differs from canonical catalog: '
                             + ', '.join(differences))
    ancestor_conflicts(owners, owners)
    ancestor_conflicts(owners, overlay)
    ancestor_conflicts(overlay, owners)
    overlap = sorted(owners.keys() & overlay.keys())
    for rel in overlap:
        if not equivalent(overlay[rel], owners[rel][1]):
            raise ValueError(f'overlay mirror differs from package: {rel}')
    return owners, versions, overlap


def query(rootfs, *args):
    return subprocess.run(['dpkg-query', '--admindir=' + str(rootfs / 'var/lib/dpkg'), *args],
                          text=True, capture_output=True, check=True, timeout=15).stdout.strip()


def verify_deployed(rootfs, owners, versions, overlap, *, only_overlap=False):
    if rootfs.is_symlink() or not rootfs.is_dir() or rootfs.resolve() == Path('/'):
        raise ValueError('missing or unsafe build rootfs')
    paths = set(overlap)
    if not only_overlap:
        paths.update(rel for rel, (pkg, _) in owners.items() if pkg in CORE)
    packages = CORE | {owners[rel][0] for rel in paths}
    for pkg in sorted(packages):
        if query(rootfs, '-W', '-f=${Status}\n${Version}', pkg) != 'install ok installed\n' + versions[pkg]:
            raise ValueError(f'package version/status mismatch: {pkg}')
    for rel in sorted(paths):
        pkg, source = owners[rel]
        target = rootfs / rel
        # Do not follow a directory symlink into the host while auditing an image.
        for parent in Path(rel).parents:
            if (rootfs / parent).is_symlink():
                raise ValueError(f'symlinked deployed ancestor: {parent}')
        if not equivalent(source, target, deployed=True):
            raise ValueError(f'deployed content/mode mismatch: {rel}')
        owner = query(rootfs, '-S', '/' + rel)
        if owner != f'{pkg}: /{rel}' and not re.fullmatch(re.escape(pkg) + r':[a-z0-9-]+: ' + re.escape('/' + rel), owner):
            raise ValueError(f'deployed dpkg ownership mismatch: {rel}: {owner}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--rootfs', action='store_true', help='verify all core package files in build/rootfs')
    mode.add_argument('--overlay-excludes', action='store_true', help='verify deployed overlaps and emit anchored rsync exclusions')
    args = parser.parse_args()
    try:
        owners, versions, overlap = inventory(PROJECT)
        if args.rootfs or args.overlay_excludes:
            verify_deployed(PROJECT / 'build/rootfs', owners, versions, overlap, only_overlap=args.overlay_excludes)
        if args.overlay_excludes:
            for rel in overlap:
                print('/' + rel)
        else:
            print(f'[PASS] Package ownership: {len(versions)} packages, {len(owners)} files, {len(overlap)} excluded overlay mirrors')
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f'[FAIL] Package ownership: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
