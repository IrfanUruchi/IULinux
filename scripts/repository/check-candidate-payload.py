#!/usr/bin/env python3
"""Read-only comparison of staged Debian file payloads and maintainer scripts.

Not a reproducible-build or runtime qualification test. The generated repository
configuration is checked against the official archive policy, not a custom URI.
"""
import hashlib
import os
from pathlib import Path, PurePosixPath
import runpy
import stat
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[2]
api = runpy.run_path(str(Path(__file__).with_name('build-candidate-repo.py')))
require = api['require']
REPO_PATH = 'etc/apt/sources.list.d/iulinux.sources'
REPO_CONTENT = ("Types: deb\n"
                "URIs: https://irfanuruchi.github.io/iulinux-archive/\n"
                f"Suites: {api['SUITE']}\n"
                "Components: main\nArchitectures: amd64\n"
                "Signed-By: /usr/share/keyrings/iulinux-archive-keyring.gpg\n").encode()


def digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        h.update(block)
    return h.hexdigest()


def source_inventory(root):
    require(root.is_dir() and not root.is_symlink(), f'Invalid source directory: {root}')
    result = {}
    def failed(exc):
        raise exc
    for parent, dirs, names in os.walk(root, followlinks=False, onerror=failed):
        base = Path(parent)
        for name in list(dirs):
            if name == '__pycache__' and not (base / name).is_symlink():
                dirs.remove(name)
            elif (base / name).is_symlink():
                dirs.remove(name)
                names.append(name)
        for name in names:
            path = base / name
            mode = path.lstat().st_mode
            if stat.S_ISREG(mode) and (name == '.gitkeep' or name.endswith(('.pyc', '.pyo'))):
                continue
            rel = path.relative_to(root).as_posix()
            if stat.S_ISLNK(mode):
                result[rel] = ('link', os.readlink(path))
            elif stat.S_ISREG(mode):
                with path.open('rb') as stream:
                    result[rel] = ('file', stat.S_IMODE(mode) & ~0o022, digest(stream))
            else:
                raise ValueError(f'Unsupported source entry: {path}')
    return result


def archive_inventory(deb, option):
    result, seen = {}, set()
    # Do not extract package paths onto the host filesystem.
    with subprocess.Popen(['dpkg-deb', option, str(deb)], stdout=subprocess.PIPE) as proc:
        try:
            with tarfile.open(fileobj=proc.stdout, mode='r|*') as archive:
                for item in archive:
                    path = PurePosixPath(item.name)
                    require(not path.is_absolute() and '..' not in path.parts,
                            f'Unsafe archive path: {item.name}')
                    rel = path.as_posix()
                    require(rel not in seen, f'Duplicate archive path: {rel}')
                    seen.add(rel)
                    require(item.uid == item.gid == 0, f'Non-root archive owner: {rel}')
                    if item.isdir():
                        continue
                    require(rel != '.', 'Invalid archive root entry')
                    if item.issym():
                        result[rel] = ('link', item.linkname)
                    elif item.isfile():
                        with archive.extractfile(item) as stream:
                            result[rel] = ('file', item.mode & 0o7777, digest(stream))
                    else:
                        raise ValueError(f'Unsupported archive entry (including hardlinks): {rel}')
            # Drain padding to avoid a broken pipe in dpkg-deb.
            while proc.stdout.read(1024 * 1024):
                pass
        except BaseException:
            proc.kill()
            raise
        finally:
            proc.stdout.close()
        require(proc.wait() == 0, f'Cannot read package archive: {deb}')
    return result


def compare(expected, actual, label):
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    changed = sorted(k for k in expected.keys() & actual.keys() if expected[k] != actual[k])
    require(not (missing or extra or changed),
            f'{label}: missing={missing}, extra={extra}, changed={changed}')


def check_package(project, pkg, deb):
    src = project / 'packaging' / pkg
    if pkg == 'iulinux-repository':
        expected = {REPO_PATH: ('file', 0o644, hashlib.sha256(REPO_CONTENT).hexdigest())}
    else:
        expected = source_inventory(src / 'rootfs')
    actual = archive_inventory(deb, '--fsys-tarfile')
    compare(expected, actual, pkg + ' data payload')
    expected_control = source_inventory(src / 'DEBIAN')
    actual_control = archive_inventory(deb, '--ctrl-tarfile')
    # dpkg-deb may serialize the control metadata; identity and dependency
    # fields are separately checked by the staging and APT release gates.
    require('control' in expected_control and 'control' in actual_control,
            pkg + ': missing control metadata')
    del expected_control['control']
    del actual_control['control']
    compare(expected_control, actual_control, pkg + ' maintainer/control files')


def check_candidate(candidate):
    rows = api['read_candidate'](candidate)
    for pkg, row in sorted(rows.items()):
        check_package(ROOT, pkg, candidate / 'packages' / row['filename'])
        print('[PASS] Current package files and maintainer/control files: ' + pkg, flush=True)


if __name__ == '__main__':
    try:
        require(len(sys.argv) == 2, 'Usage: check-candidate-payload.py CANDIDATE')
        check_candidate(Path(sys.argv[1]).resolve(strict=True))
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        sys.exit('[FAIL] ' + str(exc))
