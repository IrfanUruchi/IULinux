#!/usr/bin/python3
"""Fail-closed eligibility for interactive IULinux Store PackageKit actions.

Allow disposable casper overlays and installed IULinux desktop sessions only.
Never run package transactions as root or in build chroots. PackageKit/Polkit
remains the sole authority for package modifications.
"""
import os
import subprocess
from pathlib import Path


def _session_ok():
    return os.geteuid() != 0 and bool(os.environ.get('DBUS_SESSION_BUS_ADDRESS'))


def _boot_tokens():
    return Path('/proc/cmdline').read_text().split()


def _root_fstype():
    return subprocess.run(
        ['/usr/bin/findmnt', '-n', '-o', 'FSTYPE', '/'],
        capture_output=True, text=True, check=True, timeout=8,
    ).stdout.strip()


def live_guest():
    if not _session_ok():
        return False
    try:
        return (_root_fstype() == 'overlay' and
                any(t in _boot_tokens() for t in ('boot=casper', 'boot=live')))
    except (OSError, subprocess.SubprocessError):
        return False


def installed_iulinux():
    if not _session_ok():
        return False
    try:
        fs = _root_fstype()
        if not fs or fs in ('overlay', 'squashfs', 'tmpfs'):
            return False
        if any(t in _boot_tokens() for t in ('boot=casper', 'boot=live')):
            return False
        result = subprocess.run(
            ['/usr/bin/dpkg-query', '-W', '-f=${Status}', 'iulinux-release'],
            capture_output=True, text=True, check=False, timeout=8,
        )
        return (result.returncode == 0 and
                result.stdout.strip() == 'install ok installed')
    except (OSError, subprocess.SubprocessError):
        return False


def transactions_available():
    return live_guest() or installed_iulinux()
