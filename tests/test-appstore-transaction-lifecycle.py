#!/usr/bin/env python3
"""Pure in-memory PackageKit lifecycle tests. No GI, PackageKit, or D-Bus used."""
import ast
from pathlib import Path
import sys

path = (Path(sys.argv[1]) if len(sys.argv) > 1 else
        Path(__file__).resolve().parents[1] / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/appstore/packagekit_apply.py')
source = path.read_text()
tree = ast.parse(source)
functions = {n.name:n for n in tree.body if isinstance(n, ast.FunctionDef)}
assert {'refuse','run_transaction'} <= functions.keys()
subset = ast.Module(body=[functions['refuse'],functions['run_transaction']], type_ignores=[])

class DBusError(Exception):
    pass

class FakeParameters:
    def __init__(self, value): self.value = value
    def unpack(self): return self.value

class FakeTx:
    def __init__(self, scenario):
        self.scenario = scenario
        self.invoked = []
        self.handlers = {}
        self.cancel_count = 0
    def call_sync(self, name, *args):
        assert name == 'SetHints'
    def connect(self, signal, callback): self.handlers[signal] = callback
    def call(self, name, args, flags, timeout, cancellable, callback):
        self.invoked.append(name)
        if name == 'Cancel':
            self.cancel_count += 1
            if callback: callback(self, object())
        elif name in ('InstallPackages','RemovePackages'):
            assert args[1][0] == (2 if name == "InstallPackages" else 0)
            if name == "RemovePackages": assert args[1][2:] == (False, False)
            self.worker_cb = callback
            self.worker_name = name
        else: raise AssertionError(name)
    def call_finish(self, result):
        if self.scenario == 'auth_failure' and len(self.invoked) == 1:
            raise DBusError('Authorization refused')

class FakeControl:
    def call_sync(self, name, *args):
        assert name == 'CreateTransaction'
        return FakeParameters(('/test',))

class FakeGio:
    class BusType: SYSTEM = 1
    class DBusProxyFlags: NONE = 0
    class DBusCallFlags: NONE = 0
    def __init__(self, tx): self.tx = tx
    def bus_get_sync(self, *args): return 'fake bus'
    class DBusProxy:
        pass

class FakeLoop:
    def __init__(self, state): self.state = state
    def quit(self): self.state['quit'] = True
    def run(self):
        state = self.state
        tx = state['tx']
        tx.worker_cb(tx, object())
        if state['scenario'] == 'auth_failure': return
        if state['scenario'] in ('cancel','timeout'):
            if state['scenario'] == 'cancel':
                state['stdin'](0, state['glib'].IO_IN)
            else:
                state['timeout']()
            assert tx.cancel_count == 1, 'Cancel must be requested over PackageKit D-Bus'
            result = (2, 30)
        else:
            assert tx.cancel_count == 0
            result = (1, 30)
        tx.handlers['g-signal'](tx, '', 'Finished', FakeParameters(result))

class FakeGLib:
    class IO_IN: pass
    # actual flags are numbers supporting bitwise operations
    IO_IN = 1
    IO_HUP = 2
    IO_ERR = 4
    Error = DBusError
    def __init__(self, state): self.state = state
    def Variant(self, sig, value): return (sig, value)
    def MainLoop(self): return FakeLoop(self.state)
    def io_add_watch(self, fd, flags, callback):
        assert fd == 0
        self.state['stdin'] = callback
        return 11
    def timeout_add_seconds(self, seconds, callback):
        if seconds == 360: self.state['timeout'] = callback
        return seconds + 100
    def source_remove(self, id): return True

class FakeOS:
    def read(self, fd, n):
        assert fd == 0
        return b'CANCEL\n'

def run(scenario, action='install'):
    tx = FakeTx(scenario)
    state = {'tx':tx,'scenario':scenario}
    gio = FakeGio(tx)
    gio.DBusProxy.new_sync = lambda bus,flags,info,svc,path,iface,cancellable: FakeControl() if path == '/org/freedesktop/PackageKit' else tx
    glib = FakeGLib(state)
    state['glib'] = glib
    events = []
    ns = dict(Gio=gio, GLib=glib, os=FakeOS(), SERVICE='org.freedesktop.PackageKit',
              ROOT='/org/freedesktop/PackageKit', TRANSACTION='org.freedesktop.PackageKit.Transaction',
              SUCCESS=1, ONLY_TRUSTED=2, emit=lambda k, **kw: events.append((k,kw)))
    exec(compile(ast.fix_missing_locations(subset), str(path), 'exec'), ns)
    try:
        ns['run_transaction'](action, 'hello;2.10;amd64;ubuntu-main')
        passed = True
    except RuntimeError:
        passed = False
    if scenario == 'success':
        assert passed and tx.cancel_count == 0
    else:
        assert not passed, 'Cancellation and auth denial must not be accepted as success'
    assert tx.worker_name == ('InstallPackages' if action=='install' else 'RemovePackages')
    assert all(k in ('ready', 'status', 'progress') for k, v in events)
    return tx, events

run('success', 'install')
run('success', 'remove')
run('cancel', 'install')
run('timeout', 'install')
run('auth_failure', 'install')
print('[PASS] Mock PackageKit install and remove return only on Finished')
print('[PASS] User cancellation requests D-Bus Cancel; cancelled exit rejected')
print('[PASS] Initial timeout requests Cancel instead of exiting immediately')
print('[PASS] Authorization rejection never reports success')
print('[PASS] Tests invoked no real PackageKit service')
