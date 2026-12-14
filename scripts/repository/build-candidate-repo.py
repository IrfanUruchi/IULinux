#!/usr/bin/env python3
"""Construct an isolated unsigned APT repository from a staged core candidate."""
import argparse
import csv
import gzip
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
CORE = {'iulinux-archive-keyring', 'iulinux-desktop', 'iulinux-release',
        'iulinux-repository', 'iulinux-system', 'iulinux-update'}
SUITE = 'resolute-alpha'
HEADER = ['package', 'version', 'architecture', 'sha256', 'filename']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def regular(path):
    require(path.is_file() and not path.is_symlink(), f'Not a regular file: {path}')


def read_candidate(candidate):
    manifest = candidate / 'MANIFEST.tsv'
    sums = candidate / 'SHA256SUMS'
    package_dir = candidate / 'packages'
    regular(manifest)
    regular(sums)
    require(package_dir.is_dir() and not package_dir.is_symlink(), 'Invalid packages directory')
    rows = {}
    with manifest.open(newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f, delimiter='\t')
        require(reader.fieldnames == HEADER, 'Unexpected manifest header')
        for row in reader:
            require(None not in row and all(row.values()), 'Malformed manifest row')
            pkg, version, arch, checksum, filename = (row[k] for k in HEADER)
            require(pkg in CORE and pkg not in rows, f'Unexpected or duplicate package: {pkg}')
            require(re.fullmatch(r'[0-9][A-Za-z0-9.+:~_-]*', version), 'Invalid version')
            require(arch in ('all', 'amd64'), 'Invalid architecture')
            require(re.fullmatch(r'[0-9a-f]{64}', checksum), 'Invalid checksum')
            require(filename == f'{pkg}_{version}_{arch}.deb', 'Invalid package filename')
            path = package_dir / filename
            regular(path)
            require(digest(path) == checksum, f'Hash mismatch: {filename}')
            for field, expected in [('Package', pkg), ('Version', version), ('Architecture', arch)]:
                actual = subprocess.check_output(['dpkg-deb', '-f', str(path), field], text=True).strip()
                require(actual == expected, f'{field} mismatch: {filename}')
            rows[pkg] = row
    require(set(rows) == CORE, 'Incomplete core package manifest')
    require({p.name for p in package_dir.iterdir()} == {r['filename'] for r in rows.values()},
            'Unexpected files in staged package directory')
    expected_sums = {'MANIFEST.tsv': digest(manifest)}
    expected_sums.update({'packages/' + r['filename']: r['sha256'] for r in rows.values()})
    actual_sums = {}
    for line in sums.read_text(encoding='utf-8').splitlines():
        m = re.fullmatch(r'([0-9a-f]{64})  (.+)', line)
        require(m is not None, 'Malformed SHA256SUMS entry')
        h, name = m.groups()
        require(name not in actual_sums, 'Duplicate checksum entry')
        actual_sums[name] = h
    require(actual_sums == expected_sums, 'Checksum manifest mismatch')
    return rows


def verify_index(index, rows):
    found = set()
    for paragraph in index.read_text(encoding='utf-8').strip().split('\n\n'):
        fields = {}
        for line in paragraph.splitlines():
            if line.startswith((' ', '\t')):
                continue
            key, sep, value = line.partition(':')
            require(sep and key not in fields, 'Malformed index field')
            fields[key] = value.strip()
        pkg = fields.get('Package')
        require(pkg in rows and pkg not in found, 'Unexpected or duplicate indexed package')
        row = rows[pkg]
        for key, expected in [('Version', row['version']), ('Architecture', row['architecture']),
                              ('Filename', 'pool/main/' + row['filename']), ('SHA256', row['sha256'])]:
            require(fields.get(key) == expected, f'Index {key} mismatch: {pkg}')
        found.add(pkg)
    require(found == CORE, 'Incomplete package index')


def select_architectures(rows, architectures):
    architectures = tuple(architectures)
    require(
        architectures in (
            ('amd64',),
            ('amd64', 'arm64'),
        ),
        'Unsupported architecture set',
    )
    if 'arm64' in architectures:
        require(
            all(
                row['architecture'] == 'all'
                for row in rows.values()
            ),
            'Dual-index mode currently requires architecture-independent core packages',
        )
    return architectures


def build(candidate, architectures=('amd64',)):
    rows = read_candidate(candidate)
    architectures = select_architectures(rows, architectures)
    require(shutil.which('apt-ftparchive'), 'apt-ftparchive unavailable on build host')
    parent = ROOT / 'build/apt-repositories'
    parent.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix='repo.', dir=parent))
    try:
        pool = output / 'pool/main'
        dist = output / 'dists' / SUITE
        binary = dist / 'main/binary-amd64'
        pool.mkdir(parents=True)
        binary.mkdir(parents=True)
        for row in rows.values():
            name = row['filename']
            shutil.copyfile(candidate / 'packages' / name, pool / name)
            require(digest(pool / name) == row['sha256'], 'Copied package hash mismatch')
        index = binary / 'Packages'
        with index.open('wb') as f:
            subprocess.run(['apt-ftparchive', 'packages', 'pool/main'], cwd=output, stdout=f, check=True)
        verify_index(index, rows)
        (binary / 'Packages.gz').write_bytes(gzip.compress(index.read_bytes(), compresslevel=9, mtime=0))
        for architecture in architectures[1:]:
            target = dist / 'main' / ('binary-' + architecture)
            target.mkdir(parents=True)
            for name in ('Packages', 'Packages.gz'):
                shutil.copyfile(binary / name, target / name)
            verify_index(target / 'Packages', rows)
        # Keep the output file outside the distribution tree while hashing it.
        tmp = output / 'Release.tmp'
        with tmp.open('wb') as f:
            subprocess.run(['apt-ftparchive', '-o', 'APT::FTPArchive::Release::Origin=IULinux',
                            '-o', 'APT::FTPArchive::Release::Label=IULinux',
                            '-o', 'APT::FTPArchive::Release::Suite=alpha',
                            '-o', f'APT::FTPArchive::Release::Codename={SUITE}',
                            '-o', 'APT::FTPArchive::Release::Architectures=' + ' '.join(architectures),
                            '-o', 'APT::FTPArchive::Release::Components=main',
                            'release', 'dists/' + SUITE], cwd=output, stdout=f, check=True)
        require(tmp.stat().st_size > 0, 'Empty Release file')
        tmp.rename(dist / 'Release')
        shutil.copyfile(candidate / 'MANIFEST.tsv', output / 'CANDIDATE-MANIFEST.tsv')
    except BaseException:
        shutil.rmtree(output)
        raise
    print(f'[PASS] Isolated unsigned repository: {output}')
    print('[INFO] Not qualified, signed, or published.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument(
        '--architectures',
        choices=('amd64', 'amd64,arm64'),
        default='amd64',
    )
    args = parser.parse_args()
    os.environ['LC_ALL'] = 'C'
    os.umask(0o022)
    candidate = args.candidate.resolve(strict=True)
    require(candidate.is_dir(), 'Candidate directory missing')
    build(candidate, args.architectures.split(','))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        print(f'[FAIL] {e}', file=sys.stderr)
        sys.exit(1)
