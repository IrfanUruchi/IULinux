"""Staged native D-Bus adapters. No service startup or sysfs writes.

An authority callback must attest that native writers and client access have
been isolated, and return a device/firmware-validated profile mapping. No
production authority implementation is provided here. Default: deny writes.
"""
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

from coordinator import Snapshot

PPD = 'org.freedesktop.UPower.PowerProfiles'
LEGACY = 'net.hadess.PowerProfiles'
ASUS = 'xyz.ljones.Asusd'
TUNED = 'com.redhat.tuned'
PROPS = 'org.freedesktop.DBus.Properties'
UNITS = ('asusd.service', 'power-profiles-daemon.service', 'tuned.service',
         'tuned-ppd.service', 'iulinux-power-automation.service')
ASUS_NAMES = {0: 'Balanced', 1: 'Performance', 2: 'Quiet', 3: 'LowPower'}
TOKEN = re.compile(r'[A-Za-z0-9_-]{1,64}\Z')


@dataclass(frozen=True)
class Authority:
    provider: str
    # For ASUS, this grant must attest the supported numeric profile ABI.
    mapping: dict
    asus_path: str = '/xyz/ljones'


@dataclass(frozen=True)
class Endpoint:
    provider: str
    owner: str
    path: str
    interface: str
    property: str


def systemd_state(unit):
    if unit not in UNITS:
        raise ValueError('unknown unit')
    result = subprocess.run(['/usr/bin/systemctl', 'show', unit,
                             '-p', 'LoadState', '-p', 'ActiveState'],
                            capture_output=True, text=True, timeout=3)
    fields = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
    if not {'LoadState', 'ActiveState'} <= fields.keys():
        raise RuntimeError('unit state unavailable')
    return fields['LoadState'], fields['ActiveState']


def kernel_snapshot(root=Path('/sys/firmware/acpi')):
    current = (root / 'platform_profile').read_text().strip()
    choices = frozenset((root / 'platform_profile_choices').read_text().split())
    if not choices or current not in choices or not all(TOKEN.fullmatch(c) for c in choices):
        raise RuntimeError('invalid or unsupported kernel profile state')
    return current, choices


class DBusTransport:
    """Use unique destinations, never auto-activate a well-known service."""
    def __init__(self, bus):
        self.bus = bus

    def owners(self):
        names = set(self.bus.list_names())
        return {name: str(self.bus.get_name_owner(name)) for name in (ASUS, PPD, LEGACY, TUNED)
                if name in names}

    def get(self, endpoint, prop):
        return self.bus.call_blocking(endpoint.owner, endpoint.path, PROPS, 'Get',
                                      'ss', (endpoint.interface, prop), timeout=4)

    def set(self, endpoint, value):
        import dbus
        variant = dbus.UInt32(value, variant_level=1) if endpoint.provider == 'asus' else dbus.String(value, variant_level=1)
        self.bus.call_blocking(endpoint.owner, endpoint.path, PROPS, 'Set', 'ssv',
                               (endpoint.interface, endpoint.property, variant), timeout=4)


class NativeBackend:
    def __init__(self, transport, authority=lambda: None, units=systemd_state,
                 kernel=kernel_snapshot):
        self.transport, self.authority, self.units, self.kernel = transport, authority, units, kernel

    def _select(self):
        grant = self.authority()
        if not isinstance(grant, Authority) or not grant.mapping:
            raise RuntimeError('exclusive authority not configured')
        states = {unit: self.units(unit) for unit in UNITS}
        owners = self.transport.owners()
        def active(unit):
            return states[unit] == ('loaded', 'active')
        def blocked(unit):
            load, state = states[unit]
            return load in ('masked', 'not-found') and state in ('inactive', 'failed')
        if states[UNITS[4]][1] not in ('inactive', 'failed'):
            raise RuntimeError('legacy automation is still running')
        if grant.provider == 'asus':
            if not active(UNITS[0]) or not all(blocked(u) for u in UNITS[1:4]) or set(owners) != {ASUS}:
                raise RuntimeError('ASUS ownership conflict')
            if grant.asus_path not in ('/xyz/ljones', '/xyz/ljones/Platform'):
                raise RuntimeError('unsupported ASUS object path')
            endpoint = Endpoint('asus', owners[ASUS], grant.asus_path, 'xyz.ljones.Platform', 'PlatformProfile')
        elif grant.provider in ('ppd', 'tuned-ppd'):
            if not blocked(UNITS[0]) or ASUS in owners:
                raise RuntimeError('ASUS ownership unresolved')
            if grant.provider == 'ppd':
                if not active(UNITS[1]) or not all(blocked(u) for u in UNITS[2:4]) or TUNED in owners:
                    raise RuntimeError('PPD ownership conflict')
            elif not (blocked(UNITS[1]) and active(UNITS[2]) and active(UNITS[3]) and TUNED in owners):
                raise RuntimeError('TuneD bridge ownership conflict')
            aliases = {owners[n] for n in (PPD, LEGACY) if n in owners}
            if len(aliases) != 1 or (grant.provider == 'tuned-ppd' and owners[TUNED] in aliases):
                raise RuntimeError('ambiguous PPD bus owner')
            name = PPD if PPD in owners else LEGACY
            endpoint = Endpoint(grant.provider, owners[name], '/' + name.replace('.', '/'), name, 'ActiveProfile')
        else:
            raise RuntimeError('unsupported native provider')
        if not re.fullmatch(r':[0-9]+\.[0-9]+', endpoint.owner):
            raise RuntimeError('invalid unique D-Bus owner')
        return grant, endpoint, owners

    def _inspect(self):
        grant, endpoint, owners = self._select()
        current = self.transport.get(endpoint, endpoint.property)
        if endpoint.provider == 'asus':
            choices = self.transport.get(endpoint, 'PlatformProfileChoices')
            if type(current) is bool or not isinstance(current, int) or current not in ASUS_NAMES or any(type(v) is bool or not isinstance(v, int) for v in choices):
                raise RuntimeError('unrecognized ASUS profile ABI')
            native = ASUS_NAMES[current]
            available = {ASUS_NAMES[v] for v in choices if v in ASUS_NAMES}
        else:
            choices = self.transport.get(endpoint, 'Profiles')
            if not isinstance(current, str) or not all(isinstance(v['Profile'], str) for v in choices):
                raise RuntimeError('invalid PPD profile response')
            native = str(current)
            available = {str(v['Profile']) for v in choices}
        platform, kernel_choices = self.kernel()
        if native not in available:
            raise RuntimeError('native profile not advertised')
        mapping = {k: v for k, v in grant.mapping.items() if k in available and v in kernel_choices and v != 'custom'}
        if not mapping or native not in mapping or mapping[native] != platform:
            raise RuntimeError('current native/kernel profile mapping not verified')
        # Recheck all owners, including the TuneD writer behind the bridge.
        if (grant, endpoint, owners) != self._select():
            raise RuntimeError('authority changed during discovery')
        token = endpoint.owner + ('+' + owners[TUNED] if endpoint.provider == 'tuned-ppd' else '')
        return Snapshot(token, True, native, platform, mapping, kernel_choices), endpoint

    def snapshot(self):
        return self._inspect()[0]

    def apply(self, profile, owner):
        snap, endpoint = self._inspect()
        if snap.owner != owner or profile not in snap.mapping:
            raise RuntimeError('stale owner or unavailable profile')
        value = next(k for k, v in ASUS_NAMES.items() if v == profile) if endpoint.provider == 'asus' else profile
        self.transport.set(endpoint, value)
