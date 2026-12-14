#!/usr/bin/env python3
"""Check current IULinux package and archive integrity without a rootfs or ISO.

Default: require signatures and a clean tracked/untracked source tree.
--draft permits unsigned archives and a dirty tree for local engineering only.
Neither mode qualifies an installed-system upgrade or authorizes publication.
"""
import argparse
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
api = runpy.run_path(str(Path(__file__).with_name('verify-candidate-repo.py')))
require, regular = api['require'], api['regular']
FIELDS = ('Package', 'Version', 'Architecture', 'Depends', 'Pre-Depends',
          'Breaks', 'Conflicts', 'Replaces', 'Provides', 'Recommends',
          'Suggests', 'Enhances', 'Essential', 'Protected', 'Multi-Arch')


def fields(text):
    result = {}
    current = None
    for line in text.splitlines():
        if line.startswith((' ', '\t')):
            require(current is not None, 'Orphan control continuation')
            result[current] += ' ' + line.strip()
        else:
            key, sep, value = line.partition(':')
            require(sep and key not in result, 'Malformed or duplicate control field')
            current = key
            result[key] = value.strip()
    return result


def normalized(value):
    return ' '.join(value.split())


def check_metadata(candidate, dist, rows, architecture='amd64'):
    index = dist / 'main' / ('binary-' + architecture) / 'Packages'
    indexed = {}
    for block in re.split(r'\n\s*\n', index.read_text(encoding='utf-8').strip()):
        entry = fields(block)
        pkg = entry.get('Package')
        require(pkg in rows and pkg not in indexed, 'Unexpected index package')
        indexed[pkg] = entry
    require(set(indexed) == set(rows), 'Incomplete package index')
    for pkg, row in sorted(rows.items()):
        control = ROOT / 'packaging' / pkg / 'DEBIAN/control'
        regular(control)
        source = fields(control.read_text(encoding='utf-8'))
        deb = candidate / 'packages' / row['filename']
        binary = fields(subprocess.check_output(['dpkg-deb', '-f', str(deb)], text=True))
        for name in FIELDS:
            expected = normalized(source.get(name, ''))
            actual = normalized(binary.get(name, ''))
            require(expected == actual, f'{pkg}: source/binary {name} mismatch')
            require(actual == normalized(indexed[pkg].get(name, '')),
                    f'{pkg}: binary/index {name} mismatch')
        require(indexed[pkg].get('Size') == str(deb.stat().st_size),
                f'{pkg}: index Size mismatch')
        print(f'[PASS] Current source and indexed metadata: {pkg} {row["version"]}', flush=True)
    # Every core component is a mandatory dependency at the current floor.
    # Reject alternatives or version constraints that silently permit old code.
    system = fields((ROOT / 'packaging/iulinux-system/DEBIAN/control').read_text())
    deps = {normalized(x) for x in system.get('Depends', '').split(',')}
    for pkg, row in rows.items():
        if pkg != 'iulinux-system':
            require(f'{pkg} (>= {row["version"]})' in deps,
                    f'iulinux-system must require at least {pkg} {row["version"]}')
    print('[PASS] Mandatory core dependency floors', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('repository', type=Path)
    parser.add_argument('--draft', action='store_true')
    parser.add_argument(
        '--architectures',
        choices=('amd64', 'amd64,arm64'),
        default='amd64',
    )
    args = parser.parse_args()
    architectures = args.architectures.split(',')
    require(
        args.draft or architectures == ['amd64'],
        'ARM64 archive is draft-only until runtime qualification',
    )
    candidate = args.candidate.resolve(strict=True)
    repo = args.repository.resolve(strict=True)
    subprocess.run(['git', '-C', str(ROOT), 'diff', '--check'], check=True)
    subprocess.run(['git', '-C', str(ROOT), 'diff', '--cached', '--check'], check=True)
    dirty = subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain'], text=True)
    require(args.draft or not dirty, 'Uncommitted source changes; use --draft for local checks')
    if dirty:
        print('[INFO] Dirty source tree: draft only', flush=True)
    for name in ('check-build-residue.py', 'check-desktop-deployment.py', 'check-package-ownership.py'):
        subprocess.run([sys.executable, '-B', str(ROOT / 'scripts' / name)], check=True)
    dist, signed = api['verify'](candidate, repo, architectures)
    require(args.draft or signed, 'Signed archive required (or --draft for local checks)')
    if signed:
        api['verify_signatures'](dist)
    rows = api['api']['read_candidate'](candidate)
    for architecture in architectures:
        check_metadata(candidate, dist, rows, architecture)
    subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('check-candidate-payload.py')), str(candidate)], check=True)
    print('[PASS] APT archive and current metadata integrity' + (' (draft)' if args.draft else ' (signed)'), flush=True)
    print('[INFO] File payloads checked; not proof of reproducible builds, upgrade safety or publication readiness.')
    print('[INFO] Runtime qualification and explicit publication approval remain separate.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, EOFError, subprocess.CalledProcessError) as exc:
        print(f'[FAIL] {exc}', file=sys.stderr)
        sys.exit(1)
