#!/usr/bin/env bash
# Stage exactly the current supported core package set. No signing or publication.
set -Eeuo pipefail
export LC_ALL=C
umask 022
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
fail() { echo "[FAIL] $*" >&2; exit 1; }
[[ $# -eq 0 ]] || fail "Usage: bash scripts/repository/stage-candidate.sh"
packages=(iulinux-archive-keyring iulinux-desktop iulinux-release
          iulinux-repository iulinux-system iulinux-update)
parent="${ROOT}/build/apt-candidates"
mkdir -p -- "${parent}"
stage="$(mktemp -d "${parent}/candidate.XXXXXXXX")"
complete=0
cleanup() {
    if [[ "${complete}" == 0 ]]; then
        rm -rf -- "${stage}"
    fi
}
trap cleanup EXIT
printf 'package\tversion\tarchitecture\tsha256\tfilename\n' > "${stage}/MANIFEST.tsv"
mkdir "${stage}/packages"
for pkg in "${packages[@]}"; do
    control="${ROOT}/packaging/${pkg}/DEBIAN/control"
    [[ -f "${control}" ]] || fail "Missing control: ${pkg}"
    version="$(awk '/^Version: / {print $2; exit}' "${control}")"
    arch="$(awk '/^Architecture: / {print $2; exit}' "${control}")"
    [[ "${version}" =~ ^[0-9][A-Za-z0-9.+:~_-]*$ ]] || fail "Invalid version: ${pkg}"
    [[ "${arch}" == all || "${arch}" == amd64 ]] || fail "Unsupported architecture: ${pkg}"
    filename="${pkg}_${version}_${arch}.deb"
    input="${ROOT}/build/packages/${filename}"
    [[ -f "${input}" && ! -L "${input}" ]] || fail "Missing candidate: ${filename}"
    output="${stage}/packages/${filename}"
    cp -- "${input}" "${output}"
    [[ "$(dpkg-deb -f "${output}" Package)" == "${pkg}" ]] || fail "Package mismatch: ${filename}"
    [[ "$(dpkg-deb -f "${output}" Version)" == "${version}" ]] || fail "Version mismatch: ${filename}"
    [[ "$(dpkg-deb -f "${output}" Architecture)" == "${arch}" ]] || fail "Architecture mismatch: ${filename}"
    # Ensure current declared dependency metadata matches the selected artifact.
    for field in Depends Pre-Depends Breaks Conflicts Replaces Provides Recommends; do
        expected="$(awk -v key="${field}:" '$1 == key {sub(/^[^:]+: */, ""); print; exit}' "${control}")"
        actual="$(dpkg-deb -f "${output}" "${field}")"
        [[ "${expected}" == "${actual}" ]] || fail "${field} mismatch: ${filename}"
    done
    hash="$(sha256sum "${output}")"
    printf '%s\t%s\t%s\t%s\t%s\n' "${pkg}" "${version}" "${arch}" "${hash%% *}" "${filename}" >> "${stage}/MANIFEST.tsv"
    echo "[PASS] Selected ${filename}"
done
(
    cd "${stage}"
    sha256sum MANIFEST.tsv packages/*.deb > SHA256SUMS
    sha256sum -c SHA256SUMS
)
python3 -B "${ROOT}/scripts/repository/check-candidate-payload.py" "${stage}"
complete=1
printf '[PASS] Candidate staged (not qualified, signed, or published): %s\n' "${stage}"
