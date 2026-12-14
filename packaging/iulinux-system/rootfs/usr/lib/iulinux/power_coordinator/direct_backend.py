"""Explicitly enrolled generic ACPI writer; no OEM takeover or service mutation.

Root administrators/kernel firmware remain outside the process trust boundary.
Never use this backend on ASUS or with native profile providers available.
"""
import hashlib
import json
import os
import re
from pathlib import Path
import stat

from coordinator import Snapshot
from native_adapters import UNITS, ASUS, PPD, LEGACY, TUNED, systemd_state, kernel_snapshot

MARKER = Path('/etc/iulinux/power-coordinator.enabled')
DMI = Path('/sys/class/dmi/id')
ACPI = Path('/sys/firmware/acpi')
PROFILES = frozenset(('low-power', 'cool', 'quiet', 'balanced', 'balanced-performance', 'performance'))


def machine_identity(dmi=DMI, machine_id=Path('/etc/machine-id')):
    fields = [(dmi / key).read_text().strip() for key in
              ('sys_vendor', 'product_name', 'board_name', 'bios_version')]
    if not all(fields) or any(len(v) > 256 for v in fields):
        raise RuntimeError('DMI identity unavailable')
    if any('asus' in v.casefold() or 'asustek' in v.casefold() for v in fields):
        raise RuntimeError('ASUS requires native OEM authority; direct mode unavailable')
    local_id = machine_id.read_text().strip()
    if not re.fullmatch(r'[0-9a-f]{32}', local_id) or local_id == '0' * 32:
        raise RuntimeError('machine identity unavailable')
    return hashlib.sha256(json.dumps(fields + [local_id], ensure_ascii=True).encode('ascii')).hexdigest()


def enrollment(path=MARKER):
    # All ancestors must be root-owned and non-writable by other users.
    for parent in path.parents:
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise RuntimeError('unsafe enrollment directory')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1 or info.st_mode & 0o022 or info.st_size > 4096:
            raise RuntimeError('unsafe enrollment file')
        data = json.loads(stream.read(4097))
    if not isinstance(data, dict) or set(data) != {'schema', 'backend', 'identity', 'choices'}:
        raise RuntimeError('invalid enrollment schema')
    if type(data['schema']) is not int or data['schema'] != 1 or data['backend'] != 'generic-acpi':
        raise RuntimeError('unsupported enrollment backend')
    choices = data['choices']
    if not isinstance(choices, list) or not choices or not all(isinstance(x, str) and x in PROFILES for x in choices) or len(set(choices)) != len(choices):
        raise RuntimeError('invalid enrolled choices')
    if not isinstance(data['identity'], str) or not re.fullmatch(r'[0-9a-f]{64}', data['identity']):
        raise RuntimeError('invalid enrolled identity')
    return data


def write_profile(profile, root=ACPI):
    # sysfs attributes must not be symlinks or writable by unprivileged users.
    fd = os.open(root / 'platform_profile', os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise RuntimeError('unsafe platform profile attribute')
        data = (profile + '\n').encode('ascii')
        if os.write(fd, data) != len(data):
            raise RuntimeError('short platform profile write')
    finally:
        os.close(fd)


class DirectBackend:
    def __init__(self, transport, *, config=enrollment, identity=machine_identity,
                 units=systemd_state, kernel=kernel_snapshot, writer=write_profile):
        self.transport, self.config, self.identity = transport, config, identity
        self.units, self.kernel, self.writer = units, kernel, writer

    def _gate(self):
        config = self.config()
        identity = self.identity()
        if config['identity'] != identity:
            raise RuntimeError('hardware or firmware changed since enrollment')
        # All provider services, including legacy IULinux automation, must be
        # masked or absent. Merely stopping a daemon does not prevent activation.
        for unit in UNITS:
            if self.units(unit) not in (('masked', 'inactive'), ('masked', 'failed'),
                                        ('not-found', 'inactive'), ('not-found', 'failed')):
                raise RuntimeError('competing service not isolated: ' + unit)
        if self.transport.owners():
            raise RuntimeError('native provider bus owner still present')
        return identity, frozenset(config['choices'])

    def snapshot(self):
        identity, enrolled = self._gate()
        current, choices = self.kernel()
        if choices != enrolled or current not in choices or current == 'custom':
            raise RuntimeError('kernel capabilities changed or ambiguous profile')
        if (identity, enrolled) != self._gate():
            raise RuntimeError('authority changed during readback')
        # In direct mode native and platform are the same kernel attribute;
        # this is NOT independent OEM readback.
        return Snapshot('generic-acpi:' + identity, True, current, current,
                        {p: p for p in choices}, choices)

    def apply(self, profile, owner):
        snap = self.snapshot()
        if snap.owner != owner or profile not in snap.mapping:
            raise RuntimeError('stale authority or unsupported profile')
        if profile != snap.platform:
            self.writer(profile)
