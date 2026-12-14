#!/usr/bin/env python3
"""Verify an isolated candidate archive; optionally sign a fresh copy. Never publish."""
import argparse
import gzip
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

api = runpy.run_path(str(Path(__file__).with_name('build-candidate-repo.py')))
require, digest, regular = (api[k] for k in ('require', 'digest', 'regular'))
SUITE = api['SUITE']
ROOT = Path(__file__).resolve().parents[2]
KEYRING = ROOT / 'packaging/iulinux-archive-keyring/rootfs/usr/share/keyrings/iulinux-archive-keyring.gpg'


def verify(candidate, repo, architectures=('amd64',)):
    rows = api['read_candidate'](candidate)
    architectures = api['select_architectures'](rows, architectures)
    pool = repo / 'pool/main'
    dist = repo / 'dists' / SUITE
    # Reject symlinks and unexpected payloads in the archive tree.
    expected = {'CANDIDATE-MANIFEST.tsv', f'dists/{SUITE}/Release'}
    expected.update(
        f'dists/{SUITE}/main/binary-{arch}/{name}'
        for arch in architectures
        for name in ('Packages', 'Packages.gz')
    )
    expected.update('pool/main/' + row['filename'] for row in rows.values())
    actual = set()
    for p in repo.rglob('*'):
        require(not p.is_symlink(), f'Symlink in archive: {p}')
        if not p.is_dir():
            regular(p)
            actual.add(p.relative_to(repo).as_posix())
    signatures = {f'dists/{SUITE}/InRelease', f'dists/{SUITE}/Release.gpg'}
    require(actual == expected or actual == expected | signatures, 'Unexpected or missing archive files')
    require((repo / 'CANDIDATE-MANIFEST.tsv').read_bytes() == (candidate / 'MANIFEST.tsv').read_bytes(),
            'Candidate manifest mismatch')
    for row in rows.values():
        require(digest(pool / row['filename']) == row['sha256'], 'Pool package hash mismatch')
    expected_hashes = {}

    for arch in architectures:
        binary = dist / 'main' / ('binary-' + arch)
        index = binary / 'Packages'

        api['verify_index'](index, rows)

        require(
            gzip.decompress(
                (binary / 'Packages.gz').read_bytes()
            ) == index.read_bytes(),
            'Compressed index differs from Packages: ' + arch,
        )

        for p in (index, binary / 'Packages.gz'):
            expected_hashes[p.relative_to(dist).as_posix()] = (
                digest(p), p.stat().st_size
            )
    fields = {}
    current = None
    for line in (dist / 'Release').read_text(encoding='utf-8').splitlines():
        if line.startswith((' ', '\t')):
            require(current is not None, 'Malformed Release continuation')
            fields[current].append(line.strip())
        else:
            key, sep, value = line.partition(':')
            require(sep and key not in fields, 'Malformed or duplicate Release field')
            current = key
            fields[key] = [value.strip()] if value.strip() else []
    for key, value in {'Origin': 'IULinux', 'Label': 'IULinux', 'Suite': 'alpha',
                       'Codename': SUITE, 'Architectures': ' '.join(architectures), 'Components': 'main'}.items():
        require(fields.get(key) == [value], f'Release identity mismatch: {key}')
    hashes = {}
    for line in fields.get('SHA256', []):
        m = re.fullmatch(r'([a-f0-9]{64})\s+([0-9]+)\s+(\S+)', line)
        require(m is not None, 'Malformed Release SHA256 record')
        h, size, name = m.groups()
        require(name not in hashes, 'Duplicate Release SHA256 record')
        hashes[name] = (h, int(size))
    require(hashes == expected_hashes, 'Release SHA256 index mismatch')
    return dist, signatures <= actual


def verify_signatures(dist):
    regular(KEYRING)
    with tempfile.TemporaryDirectory(prefix='iulinux-gpgv.') as tmp:
        base = ['gpgv', '--homedir', tmp, '--keyring', str(KEYRING), '--weak-digest', 'SHA1']
        clear = Path(tmp) / 'Release.verified'
        subprocess.run(base + ['--output', str(clear), str(dist / 'InRelease')], check=True)
        require(clear.read_bytes() == (dist / 'Release').read_bytes(), 'InRelease payload mismatch')
        subprocess.run(base + [str(dist / 'Release.gpg'), str(dist / 'Release')], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('repository', type=Path)
    parser.add_argument('--sign', metavar='FINGERPRINT', help='sign a new isolated copy using the local GPG key')
    parser.add_argument('--require-signed', action='store_true')
    parser.add_argument(
        '--architectures',
        choices=('amd64', 'amd64,arm64'),
        default='amd64',
    )
    args = parser.parse_args()
    architectures = args.architectures.split(',')
    candidate = args.candidate.resolve(strict=True)
    repo = args.repository.resolve(strict=True)
    dist, signed = verify(candidate, repo, architectures)
    if signed:
        verify_signatures(dist)
    if args.sign:
        require(not signed, 'Signing requires an unsigned repository')
        require(re.fullmatch(r'(?:[A-Fa-f0-9]{40}|[A-Fa-f0-9]{64})', args.sign), 'Use a full key fingerprint')
        regular(KEYRING)
        output = Path(tempfile.mkdtemp(prefix='signed.', dir=repo.parent))
        try:
            shutil.copytree(repo, output, dirs_exist_ok=True)
            target, _ = verify(candidate, output, architectures)
            base = ['gpg', '--local-user', args.sign, '--digest-algo', 'SHA256']
            subprocess.run(base + ['--output', str(target / 'InRelease'), '--clearsign', str(target / 'Release')], check=True)
            subprocess.run(base + ['--output', str(target / 'Release.gpg'), '--armor', '--detach-sign', str(target / 'Release')], check=True)
            target, signed = verify(candidate, output, architectures)
            require(signed, 'Signature files missing')
            verify_signatures(target)
        except BaseException:
            shutil.rmtree(output)
            raise
        repo = output
    require(not args.require_signed or signed, 'Signed repository required')
    print(f'[PASS] Candidate archive integrity: {repo}')
    print('[PASS] Both signatures verified with project keyring' if signed else '[INFO] Unsigned archive')
    print('[INFO] Not runtime-qualified or published.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, EOFError, subprocess.CalledProcessError) as e:
        print(f'[FAIL] {e}', file=sys.stderr)
        sys.exit(1)
