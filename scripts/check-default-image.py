#!/usr/bin/env python3
"""Read-only default-image policy. Never apply to an installed user system."""
import fnmatch
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

# These are default-image exclusions, not prohibitions on user installations.
EXCLUDED = (
    'docker-ce', 'docker-ce-*', 'docker.io', 'docker-compose*', 'docker-buildx*',
    'containerd', 'containerd.io', 'podman-docker', 'nvidia-container-toolkit*',
    'npm', 'yarnpkg', 'pnpm', 'nodejs', 'nodejs-doc', 'pipx',
)
REVIEW = ('build-essential', 'gcc', 'clang', 'cmake', 'gdb', 'lldb',
          'git-lfs', 'python3-dev', 'python3-pip', 'python3-venv', 'ccache')


def audit(image, forbidden):
    if not image.is_dir() or image.is_symlink():
        raise ValueError('Missing or symlinked build rootfs')
    db = image / 'var/lib/dpkg'
    if not (db / 'status').is_file():
        raise ValueError('Missing rootfs package database')
    output = subprocess.check_output(
        ['dpkg-query', '--admindir=' + str(db), '-W',
         '-f=${Package}\\t${db:Status-Status}\\n'], text=True)
    installed = set()
    for line in output.splitlines():
        package, status = line.split('\t')
        if status == 'installed':
            installed.add(package)
        elif status not in ('not-installed', 'config-files'):
            raise ValueError('Unfinished package state: ' + package + ' ' + status)
    if not {'iulinux-system', 'iulinux-desktop'} <= installed:
        raise ValueError('Core packages missing; not a complete IULinux image')
    patterns = list(EXCLUDED)
    patterns.extend(line.split('#', 1)[0].strip() for line in forbidden.read_text().splitlines())
    errors = ['Excluded default package: ' + p for p in sorted(installed)
              if any(fnmatch.fnmatchcase(p, pattern) for pattern in patterns if pattern)]
    apt = image / 'etc/apt'
    sources = [apt / 'sources.list'] + list((apt / 'sources.list.d').glob('*.list')) + list((apt / 'sources.list.d').glob('*.sources'))
    for source in sources:
        if source.is_file():
            if source.is_symlink():
                errors.append('Unexpected APT source symlink: ' + str(source.relative_to(image)))
                continue
            if 'download.docker.com' in source.read_text(errors='replace').lower():
                errors.append('Docker repository configuration: ' + str(source.relative_to(image)))
    for rel in ('etc/apt/keyrings/docker.asc', 'etc/apt/keyrings/docker.gpg',
                'usr/share/keyrings/docker-archive-keyring.gpg'):
        path = image / rel
        if path.exists() or path.is_symlink():
            errors.append('Docker repository key: ' + rel)
    for directory in ('etc/systemd/system', 'etc/systemd/user'):
        for entry in (image / directory).rglob('*'):
            if entry.is_symlink() and re.fullmatch(r'(docker|containerd)\.(service|socket)', entry.name):
                errors.append('Container service/socket link: ' + str(entry.relative_to(image)))
    return errors, sorted(installed.intersection(REVIEW))


def main():
    if len(sys.argv) != 1:
        raise ValueError('Usage: python3 -B scripts/check-default-image.py (canonical build/rootfs only)')
    errors, review = audit(ROOT / 'build/rootfs', ROOT / 'packages/forbidden.list')
    for package in review:
        print('[REVIEW] Development-related package; inspect required dependency: ' + package)
    for error in errors:
        print('[FAIL] ' + error, file=sys.stderr)
    if errors:
        return 1
    print('[PASS] Default-image exclusion policy (offline package/configuration audit)')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print('[FAIL] ' + str(exc), file=sys.stderr)
        sys.exit(1)
