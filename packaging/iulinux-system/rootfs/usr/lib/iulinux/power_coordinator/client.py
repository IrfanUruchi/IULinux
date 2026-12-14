"""One-shot coordinator request client. No native fallback, activation or retry.

A transport failure after submission is ambiguous. Never issue another request
implicitly. The generation and phase in GetState are the only result contract.
"""
import re
import time

BUS = 'org.iulinux.PowerCoordinator1'
PATH = '/org/iulinux/PowerCoordinator1'
MAX_GENERATION = (1 << 64) - 1


class Uncertain(RuntimeError):
    pass


class Client:
    def __init__(self, bus, *, clock=time.monotonic, sleep=time.sleep):
        self.bus, self.clock, self.sleep = bus, clock, sleep

    def owner(self):
        owner = str(self.bus.get_name_owner(BUS))
        if not re.fullmatch(r':[0-9]+\.[0-9]+', owner):
            raise Uncertain('Invalid coordinator owner')
        if int(self.bus.get_unix_user(owner)) != 0:
            raise Uncertain('Coordinator owner is not root')
        return owner

    def _call(self, owner, method, signature='', args=(), timeout=5):
        if self.owner() != owner:
            raise Uncertain('Coordinator owner changed')
        result = self.bus.call_blocking(owner, PATH, BUS, method, signature, args,
                                        timeout=timeout)
        if self.owner() != owner:
            raise Uncertain('Coordinator owner changed')
        return result

    def state(self, owner, timeout=5):
        result = self._call(owner, 'GetState', timeout=timeout)
        if not isinstance(result, dict):
            raise Uncertain('Invalid coordinator response')
        generation = result.get('generation')
        if (isinstance(generation, bool) or not isinstance(generation, int)
                or not 0 <= generation <= MAX_GENERATION):
            raise Uncertain('Invalid coordinator generation')
        if result.get('phase') not in ('Idle', 'Requested', 'Pending', 'Applied', 'Uncertain'):
            raise Uncertain('Invalid coordinator phase')
        return result

    def request(self, profile, *, timeout=60):
        if not isinstance(profile, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', profile):
            raise ValueError('Invalid native profile')
        if not 0 < timeout <= 120:
            raise ValueError('Invalid request timeout')
        deadline = self.clock() + timeout
        def remaining():
            left = deadline - self.clock()
            if left <= 0:
                raise Uncertain('Request timed out; inspect state before another request')
            return min(5, left)
        try:
            owner = self.owner()
            before = self.state(owner, remaining())
            generation = int(before['generation'])
            if before['phase'] in ('Requested', 'Pending') or generation == MAX_GENERATION:
                raise Uncertain('Coordinator busy or generation exhausted')
            # dbus-python needs an explicit uint64 rather than an inferred int32.
            # call_blocking marshals the arguments using the given signature.
            accepted = self._call(owner, 'RequestProfile', 'st', (profile, generation), remaining())
            if (isinstance(accepted, bool) or not isinstance(accepted, int)
                    or accepted != generation + 1):
                raise Uncertain('Unexpected accepted generation')
            while True:
                state = self.state(owner, remaining())
                if state['generation'] != accepted or state.get('requested') != profile:
                    raise Uncertain('Request superseded or state inconsistent')
                phase = state['phase']
                if phase == 'Applied':
                    if state.get('native') != profile or not state.get('platform') or not state.get('owner'):
                        raise Uncertain('Incomplete verified readback')
                    return state
                if phase not in ('Requested', 'Pending'):
                    raise Uncertain('Coordinator could not verify the profile')
                self.sleep(min(0.2, remaining()))
        except Uncertain:
            raise
        except Exception as exc:
            raise Uncertain('Coordinator request unavailable or uncertain; no retry performed') from exc


def main(argv=None):
    import argparse
    import json
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile')
    args = parser.parse_args(argv)
    try:
        import dbus
        try:
            bus = dbus.SystemBus()
        except Exception as exc:
            raise Uncertain('System bus unavailable') from exc
        result = Client(bus).request(args.profile)
        print(json.dumps(dict(result), sort_keys=True))
    except (ValueError, Uncertain, ImportError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
