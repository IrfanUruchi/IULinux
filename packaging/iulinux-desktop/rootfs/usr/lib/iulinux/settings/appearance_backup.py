"""Local, unprivileged KDE appearance snapshots. No hardware or system policy restoration."""
import base64
import binascii
from contextlib import contextmanager
import difflib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
import uuid

FILES = ('kdeglobals', 'breezerc')
STORE = 'iulinux-appearance-backups'
LIMIT = 256 * 1024
MAX_DOCUMENT = 1024 * 1024
NAME = re.compile(r'[0-9]{8}T[0-9]{6}Z-[0-9a-f]{32}\.json')
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


def require_user():
    if os.geteuid() == 0:
        raise ValueError('Appearance backup must run as the desktop user')


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def machine_scope():
    value = Path('/etc/machine-id').read_text(encoding='ascii').strip()
    if not re.fullmatch(r'[0-9a-f]{32}', value) or value == '0' * 32:
        raise ValueError('Machine identity unavailable')
    return hashlib.sha256(('iulinux-appearance-v1:' + value).encode()).hexdigest()


def read_file(directory, name, limit, *, missing=False, private=False):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=directory)
    except FileNotFoundError:
        if missing:
            return None
        raise
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1
                or info.st_mode & (0o022 | 0o7000) or (private and info.st_mode & 0o077)
                or info.st_size > limit):
            raise ValueError('Unsafe or oversized file: ' + name)
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError('Oversized file: ' + name)
        return data


def write_new(directory, name, data):
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        os.unlink(name, dir_fd=directory)
        raise


def atomic_replace(directory, name, data, expected):
    tmp = '.iulinux-restore-' + uuid.uuid4().hex
    write_new(directory, tmp, data)
    try:
        if read_file(directory, name, LIMIT, missing=True) != expected:
            raise ValueError('Configuration changed since preview; no restore performed')
        os.replace(tmp, name, src_dir_fd=directory, dst_dir_fd=directory)
    finally:
        try:
            os.unlink(tmp, dir_fd=directory)
        except FileNotFoundError:
            pass


class BackupStore:
    def __init__(self, config=None, scope=None):
        self.config = Path(config if config is not None else (os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config'))
        self.scope = scope if scope is not None else machine_scope()
        if not self.config.is_absolute():
            raise ValueError('Configuration directory must be absolute')

    @contextmanager
    def opened(self, create=False):
        require_user()
        cfg = os.open(self.config, DIR_FLAGS)
        try:
            info = os.fstat(cfg)
            if info.st_uid != os.geteuid():
                raise ValueError('Unsafe configuration directory: not owned by your user. '
                                 'Ask your administrator to review its ownership.')
            if info.st_mode & 0o022:
                raise ValueError('Unsafe configuration directory: group or other users can write. '
                                 'If this is your private configuration directory, remove group and other '
                                 'write permissions, then retry. Existing permissions are not changed automatically.')
            if create:
                try:
                    os.mkdir(STORE, 0o700, dir_fd=cfg)
                except FileExistsError:
                    pass
            try:
                store = os.open(STORE, DIR_FLAGS, dir_fd=cfg)
            except FileNotFoundError:
                yield cfg, None
                return
            try:
                info = os.fstat(store)
                if info.st_uid != os.geteuid() or info.st_mode & 0o077:
                    raise ValueError('Backup directory must be private')
                # Lock the directory itself; no lock file or side effect on read-only listing.
                fcntl.flock(store, fcntl.LOCK_EX | fcntl.LOCK_NB)
                yield cfg, store
            finally:
                os.close(store)
        finally:
            os.close(cfg)

    def list(self):
        with self.opened() as (_, store):
            if store is None:
                return []
            return sorted((name for name in os.listdir(store) if NAME.fullmatch(name)), reverse=True)[:100]

    def _snapshot(self, cfg, store, kind):
        entries = {}
        for name in FILES:
            data = read_file(cfg, name, LIMIT, missing=True)
            entries[name] = None if data is None else {'sha256': digest(data), 'base64': base64.b64encode(data).decode('ascii')}
        stamp = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())
        name = stamp + '-' + uuid.uuid4().hex + '.json'
        document = {'schema_version': 1, 'scope': self.scope, 'kind': kind, 'files': entries}
        write_new(store, name, json.dumps(document, sort_keys=True).encode('ascii'))
        os.fsync(store)
        return name

    def create(self):
        with self.opened(create=True) as (cfg, store):
            return self._snapshot(cfg, store, 'manual')

    def _load(self, store, backup, name):
        if not isinstance(backup, str) or not NAME.fullmatch(backup) or name not in FILES or store is None:
            raise ValueError('Unknown backup or configuration file')
        raw = read_file(store, backup, MAX_DOCUMENT, private=True)
        doc = json.loads(raw)
        if (not isinstance(doc, dict) or set(doc) != {'schema_version', 'scope', 'kind', 'files'}
                or type(doc['schema_version']) is not int or doc['schema_version'] != 1
                or doc['scope'] != self.scope or doc['kind'] not in ('manual', 'recovery')
                or not isinstance(doc['files'], dict) or set(doc['files']) != set(FILES)):
            raise ValueError('Incompatible backup schema or machine')
        decoded = {}
        for key, item in doc['files'].items():
            if item is None:
                decoded[key] = None
                continue
            if not isinstance(item, dict) or set(item) != {'sha256', 'base64'} or not isinstance(item['base64'], str):
                raise ValueError('Invalid backup entry')
            try:
                data = base64.b64decode(item['base64'], validate=True)
            except (binascii.Error, ValueError) as exc:
                raise ValueError('Invalid backup encoding') from exc
            if len(data) > LIMIT or digest(data) != item['sha256']:
                raise ValueError('Backup integrity check failed')
            decoded[key] = data
        if decoded[name] is None:
            raise ValueError('Selected file was absent in backup; deletion is not supported')
        return decoded[name], digest(raw)

    def _preview(self, cfg, store, backup, name):
        data, backup_hash = self._load(store, backup, name)
        current = read_file(cfg, name, LIMIT, missing=True)
        token = digest(json.dumps([backup, name, backup_hash, digest(current)]).encode())
        # Bounded local text preview; not included in the backup list or any report.
        before = (current or b'').decode('utf-8', errors='replace').splitlines()
        after = data.decode('utf-8', errors='replace').splitlines()
        if len(before) + len(after) <= 4000:
            diff = '\n'.join(difflib.unified_diff(before, after, fromfile='Current', tofile='Backup', n=2))
            diff = diff[:16000] + ('\n[Preview truncated]' if len(diff) > 16000 else '')
        else:
            diff = 'Detailed preview unavailable: configuration contains too many lines.'
        return {'file': name, 'backup': backup, 'current_sha256': digest(current),
                'backup_sha256': digest(data), 'current_bytes': len(current) if current is not None else None,
                'backup_bytes': len(data), 'changed': data != current, 'token': token, 'diff': diff}, data, current

    def preview(self, backup, name):
        with self.opened() as (cfg, store):
            return self._preview(cfg, store, backup, name)[0]

    def restore(self, backup, name, token):
        with self.opened() as (cfg, store):
            preview, data, current = self._preview(cfg, store, backup, name)
            if not isinstance(token, str) or token != preview['token']:
                raise ValueError('Backup or current configuration changed; preview again')
            if not preview['changed']:
                raise ValueError('No changes to restore')
            recovery = self._snapshot(cfg, store, 'recovery')
            try:
                atomic_replace(cfg, name, data, current)
            except (OSError, ValueError) as exc:
                raise ValueError(f'Restore not confirmed: {exc}. Recovery snapshot: {recovery}') from exc
            # The replacement has happened; do not claim it failed without reporting recovery.
            try:
                os.fsync(cfg)
                verified = read_file(cfg, name, LIMIT) == data
            except (OSError, ValueError):
                verified = False
            return {'recovery': recovery, 'verified': verified}
