#!/usr/bin/env python3
"""Read-only gate for source payloads; not an installed-system cleanup tool."""
import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def unwanted(name):
    return (name in {'.git', '.svn', '.DS_Store', 'Thumbs.db'} or
            name.endswith(('.bak', '.orig', '.rej', '.swp', '.swo', '~')) or
            (name.startswith('.#') and len(name) > 2) or
            (name.startswith('#') and name.endswith('#')))


def audit(roots):
    findings = []
    def fail(exc):
        raise exc
    for root in roots:
        if root.is_symlink() or not root.is_dir():
            raise ValueError('Missing or symlinked source: ' + str(root))
        for directory, dirs, files in os.walk(root, followlinks=False, onerror=fail):
            for name in sorted(dirs + files):
                if unwanted(name):
                    findings.append(str(Path(directory) / name))
            # Existing build scripts already exclude Python caches. Do not
            # fail a build just because an excluded interpreter cache exists.
            dirs[:] = [d for d in dirs if d != '__pycache__' and not unwanted(d)]
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package-source', type=Path)
    args = parser.parse_args()
    if args.package_source is not None:
        roots = [args.package_source / 'DEBIAN', args.package_source / 'rootfs']
    else:
        roots = [ROOT / 'overlay', ROOT / 'packaging']
    for finding in (findings := audit(roots)):
        print('[FAIL] Possible development residue: ' + finding, file=sys.stderr)
    if findings:
        return 1
    print('[PASS] No editor backups, patch rejects or VCS metadata in checked source payloads')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        sys.exit('[FAIL] ' + str(exc))
