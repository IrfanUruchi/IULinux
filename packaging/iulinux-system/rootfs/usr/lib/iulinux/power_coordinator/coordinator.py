"""Inactive coordinator core. A backend must establish exclusive ownership.

The core never opens sysfs for writing or activates a native service. It accepts
only an adapter with a validated native-profile -> kernel-profile mapping.
"""
from dataclasses import asdict, dataclass
import fcntl
import json
import os
from pathlib import Path
import stat
import tempfile
import threading

MAX_GENERATION = (1 << 64) - 1
PHASES = {'Idle', 'Requested', 'Pending', 'Applied', 'Uncertain'}


@dataclass(frozen=True)
class State:
    generation: int = 0
    phase: str = 'Idle'
    requested: str = ''
    native: str = ''
    platform: str = ''
    owner: str = ''
    reason: str = ''


@dataclass(frozen=True)
class Snapshot:
    # Owner token must include the native D-Bus unique owner, not just a name.
    owner: str
    exclusive: bool
    native: str
    platform: str
    # Validated device-specific mapping; no guessed universal translations.
    mapping: dict
    platform_choices: frozenset


class Busy(RuntimeError):
    pass


class Stale(RuntimeError):
    pass


class Journal:
    """Private state directory, process lifetime lock, atomic durable writes."""
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, exist_ok=True)
        info = self.directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError('unsafe coordinator state directory')
        self.path = self.directory / 'state.json'
        self.lock = os.open(self.directory / 'lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        try:
            info = os.fstat(self.lock)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077 or info.st_nlink != 1:
                raise ValueError('unsafe coordinator lock')
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.lock is not None:
            os.close(self.lock)
            self.lock = None

    def load(self):
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        except FileNotFoundError:
            return State()
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077 or info.st_nlink != 1 or info.st_size > 4096:
                raise ValueError('unsafe coordinator journal')
            raw = json.loads(stream.read(4097))
        if not isinstance(raw, dict) or set(raw) != set(asdict(State())):
            raise ValueError('incomplete generation journal')
        value = State(**raw)
        if type(value.generation) is not int or not 0 <= value.generation <= MAX_GENERATION or value.phase not in PHASES:
            raise ValueError('invalid generation journal')
        for key in ('phase', 'requested', 'native', 'platform', 'owner', 'reason'):
            if type(getattr(value, key)) is not str or len(getattr(value, key)) > 256:
                raise ValueError('invalid state field')
        if (value.generation == 0) != (value.phase == 'Idle'):
            raise ValueError('invalid initial generation')
        return value

    def save(self, state):
        data = json.dumps(asdict(state), ensure_ascii=True, separators=(',', ':')).encode('ascii')
        if len(data) > 4096:
            raise ValueError('oversized state')
        fd, name = tempfile.mkstemp(dir=self.directory, prefix='.state-')
        try:
            with os.fdopen(fd, 'wb') as stream:
                os.fchmod(stream.fileno(), 0o600)
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.path)
            directory = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            try:
                os.unlink(name)
            except FileNotFoundError:
                pass


class Coordinator:
    def __init__(self, journal, backend, notify=lambda state: None):
        self.journal, self.backend, self.notify = journal, backend, notify
        self._lock = threading.RLock()
        self._poisoned = False
        self.state = journal.load()
        # A historical Applied state is not proof of current physical state.
        # Never replay an interrupted or historical request at daemon startup.
        if self.state.phase != 'Idle':
            self._set(State(self.state.generation, 'Uncertain', self.state.requested,
                            reason='Restart: current physical state not verified'))

    def _set(self, state):
        if self._poisoned:
            raise RuntimeError('coordinator journal requires restart')
        try:
            self.journal.save(state)
        except Exception:
            # Even an error after atomic rename is ambiguous. Do not accept
            # another generation or issue another write until restart.
            self._poisoned = True
            raise
        self.state = state
        try:
            self.notify(state)
        except Exception:
            # Notification failure cannot justify replaying a physical write.
            pass

    def get(self):
        with self._lock:
            if self._poisoned:
                raise RuntimeError('coordinator journal requires restart')
            return self.state

    def request(self, profile, expected_generation):
        with self._lock:
            if self._poisoned:
                raise RuntimeError('coordinator journal requires restart')
            if type(expected_generation) is not int or expected_generation != self.state.generation:
                raise Stale('request generation no longer current')
            if self.state.phase in ('Requested', 'Pending'):
                raise Busy('one request already in flight')
            if type(profile) is not str or not profile or len(profile) > 64 or not profile.isascii() or not all(c.isalnum() or c in '-_' for c in profile):
                raise ValueError('invalid native profile identifier')
            if self.state.generation == MAX_GENERATION:
                raise OverflowError('generation sequence exhausted')
            value = State(self.state.generation + 1, 'Requested', profile)
            self._set(value)
            return value.generation

    @staticmethod
    def _expected(snapshot, profile):
        if not snapshot.exclusive or not snapshot.owner or len(snapshot.owner) > 256:
            raise RuntimeError('exclusive native provider not established')
        expected = snapshot.mapping.get(profile)
        if not isinstance(expected, str) or not expected or expected not in snapshot.platform_choices or expected == 'custom':
            raise RuntimeError('no validated kernel mapping for requested profile')
        return expected

    def process(self, generation):
        with self._lock:
            if self._poisoned:
                raise RuntimeError('coordinator journal requires restart')
            current = self.state
            if current.generation != generation or current.phase != 'Requested':
                return current  # stale callbacks cannot write
            profile = current.requested
            self._set(State(generation, 'Pending', profile))
            before = after = None
            try:
                before = self.backend.snapshot()
                expected = self._expected(before, profile)
                if before.native != profile or before.platform != expected:
                    # Adapter must recheck the unique owner at write time and
                    # send only to that owner; no direct sysfs writes.
                    self.backend.apply(profile, before.owner)
                after = self.backend.snapshot()
                if (after.owner != before.owner or self._expected(after, profile) != expected
                        or after.native != profile or after.platform != expected):
                    raise RuntimeError('native owner or physical profile readback mismatch')
                result = State(generation, 'Applied', profile, after.native, after.platform, after.owner)
            except Exception:
                # Never retry or rollback an ambiguous request. Another actor
                # may have changed the platform after the original write.
                result = State(generation, 'Uncertain', profile, reason='Provider, write, or physical verification failed')
            # If persistence fails here, disable this instance; startup never replays.
            self._set(result)
            return result

    def reconcile(self):
        """Invalidate a previously verified result without issuing any write."""
        with self._lock:
            if self._poisoned:
                raise RuntimeError('coordinator journal requires restart')
            old = self.state
            if old.phase != 'Applied':
                return old
            try:
                now = self.backend.snapshot()
                expected = self._expected(now, old.requested)
                if now.owner == old.owner and now.native == old.requested and now.platform == expected == old.platform:
                    return old
            except Exception:
                pass
            value = State(old.generation, 'Uncertain', old.requested, reason='Previously verified state changed or became unavailable')
            self._set(value)
            return value
