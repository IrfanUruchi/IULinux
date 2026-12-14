#!/usr/bin/python3
"""Guarded PackageKit transactions for installed IULinux and live test guests.
Normal desktop session; never sudo. Require previously shown preview, re-simulate,
compare exact action and package identities; upstream PackageKit/Polkit authorizes.
JSON-lines protocol consumed by the Qt frontend. Release validation pending.
"""
import argparse
import json
import os
import subprocess
import sys
from gi.repository import Gio, GLib
from packagekit_client import PACKAGE_RE, SERVICE, ROOT, TRANSACTION
from packagekit_preview import preview_install, preview_remove
from transaction_eligibility import live_guest, transactions_available

SUCCESS = 1
INSTALLING = 12
REMOVING = 13
MAX_ROWS = 600
ONLY_TRUSTED = 1 << 1  # PackageKit transaction flag bitfield, not enum ordinal


def emit(kind, **data):
    print(json.dumps({'kind': kind, **data}, ensure_ascii=False), flush=True)


def refuse(message):
    raise RuntimeError(message)


def installed_snapshot():
    """Read dpkg's database once; query failure is never 'not installed'."""
    proc = subprocess.run(
        ['/usr/bin/dpkg-query', '-W', '-f=${Package}\t${Architecture}\t${db:Status-Status}\t${Version}\n'],
        capture_output=True, text=True, timeout=12, check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        refuse('Unable to verify dpkg package database')
    result = {}
    for line in proc.stdout.splitlines():
        fields = line.split('\t')
        if len(fields) != 4:
            refuse('Malformed dpkg package state')
        name, arch, state, version = fields
        if not name or not arch or not state or (name, arch) in result:
            refuse('Ambiguous dpkg package state')
        result[(name, arch)] = (state, version)
    return result


def installed(package):
    return any(name == package and state == 'installed'
               for (name, _), (state, _) in installed_snapshot().items())


def verify_result(action, plan, snapshot):
    for row in plan['packages']:
        name, version, arch, _ = _canonical_apt_identity(row['package_id'])
        observed = snapshot.get((name, arch))
        if action == 'install' and observed != ('installed', version):
            refuse('Installed package state differs from approved plan: ' + name)
        if action == 'remove' and observed is not None and observed[0] not in ('not-installed', 'config-files'):
            refuse('Removal not confirmed by dpkg: ' + name)


def signature(data):
    rows = data.get('packages')
    if not isinstance(rows, list) or not (1 <= len(rows) <= MAX_ROWS):
        refuse('Missing, empty, or excessive dependency plan')
    if data.get('package_count') != len(rows):
        refuse('Dependency count inconsistent')
    pairs = []
    for item in rows:
        if not isinstance(item, dict):
            refuse('Invalid package plan row')
        pkgid = item.get('package_id')
        info = item.get('info_code')
        if not isinstance(pkgid, str) or len(pkgid.split(';')) != 4:
            refuse('Malformed planned package identity')
        if type(info) is not int:
            refuse('Malformed planned operation')
        _canonical_apt_identity(pkgid)
        pairs.append((info, pkgid))
    if len(pairs) != len(set(pairs)) or len({(info, _canonical_apt_identity(pkgid)) for info, pkgid in pairs}) != len(pairs):
        refuse('Repeated package plan entries')
    return sorted(pairs)


def _canonical_apt_identity(package_id):
    """Match PackageKit's auto/manual annotations without losing repo identity.

    Compare name, epoch/version, architecture AND Ubuntu repository exactly.
    Only recognized PackageKit-Apt plan prefixes may be normalized.
    """
    parts = package_id.split(';')
    if len(parts) != 4 or not all(parts):
        refuse('Invalid package identity in dependency plan')
    name, version, arch, source = parts
    for prefix in ('+manual:', '+auto:', 'manual:', 'auto:'):
        if source.startswith(prefix):
            source = source[len(prefix):]
            break
    if not source.startswith('ubuntu-') or ':' in source:
        refuse('Unexpected package repository identity')
    return name, version, arch, source


def validate_plan(action, package, original, fresh):
    if action not in ('install', 'remove'):
        refuse('Invalid package operation')
    for data in (original, fresh):
        if (not isinstance(data, dict) or data.get('action') != action
                or data.get('requested_package') != package
                or data.get('simulated') is not True or data.get('read_only') is not True
                or data.get('transaction_exit_code') != SUCCESS):
            refuse('Transaction plan lacks successful read-only simulation')
    if original.get('resolved_package_id') != fresh.get('resolved_package_id'):
        refuse('Package identity changed since confirmation; preview again')
    expected = signature(original)
    actual = signature(fresh)
    if expected != actual:
        refuse('Dependency plan changed since confirmation; preview again')
    code = INSTALLING if action == 'install' else REMOVING
    if any(info != code for info, _ in actual):
        refuse('Transaction would perform an unexpected package action')
    names = [identity.split(';', 1)[0] for _, identity in actual]
    if names.count(package) != 1:
        refuse('Requested application absent or duplicated in plan')
    if action == 'remove' and (len(actual) != 1 or names != [package]):
        refuse('Removal must affect only the requested package')
    # PackageKit-Apt Resolve usually supplies the plain repository, while
    # simulated plan rows can carry +manual: or +auto: origin annotations.
    # Normalize ONLY those annotations; verify exact name/version/arch/repo.
    requested = _canonical_apt_identity(fresh['resolved_package_id'])
    target_rows = [pkgid for info, pkgid in actual
                   if info == code and _canonical_apt_identity(pkgid) == requested]
    if len(target_rows) != 1:
        refuse('Resolved package identity differs from dependency plan')
    return fresh['resolved_package_id']


def run_transaction(action, package_id):
    """Wait for PackageKit Finished; Cancel is a request, never a kill."""
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    control = Gio.DBusProxy.new_sync(bus, Gio.DBusProxyFlags.NONE,
                                     None, SERVICE, ROOT, SERVICE, None)
    path = control.call_sync('CreateTransaction', None, Gio.DBusCallFlags.NONE,
                             8000, None).unpack()[0]
    if not isinstance(path, str) or not path.startswith('/'):
        refuse('Invalid PackageKit transaction object path')
    tx = Gio.DBusProxy.new_sync(bus, Gio.DBusProxyFlags.NONE,
                                 None, SERVICE, path, TRANSACTION, None)
    tx.call_sync('SetHints', GLib.Variant('(as)', (['interactive=true'],)),
                 Gio.DBusCallFlags.NONE, 8000, None)
    errors, finished = [], []
    loop = GLib.MainLoop()
    last = [None]
    cancel_pending = [False]
    cancel_sent = [False]
    grace_source = [None]
    timeout_pending = [True]
    watch_active = [True]

    def on_signal(_proxy, _sender, name, parameters):
        data = parameters.unpack()
        if name == 'ErrorCode':
            errors.append(str(data)[:700])
        elif name == 'Finished':
            finished.append(data)
            loop.quit()
        elif name == 'StatusChanged':
            emit('status', text='PackageKit working…')

    def on_properties(_proxy, _changed, _invalidated):
        value = tx.get_cached_property('Percentage')
        if value is None:
            return
        percent = value.unpack()
        if isinstance(percent, int) and 0 <= percent <= 100 and percent != last[0]:
            last[0] = percent
            emit('progress', percentage=percent)

    def cancel_reply(proxy, result):
        try:
            proxy.call_finish(result)
        except GLib.Error as exc:
            # Failed cancel request does not imply the transaction stopped.
            emit('status', text='Cancellation unavailable; waiting for PackageKit result: '
                 + str(exc)[:180])

    def send_cancel():
        if cancel_sent[0] or finished:
            return
        cancel_sent[0] = True
        emit('status', text='Cancellation requested; waiting for PackageKit…')
        try:
            tx.call('Cancel', None, Gio.DBusCallFlags.NONE, 10000, None, cancel_reply)
        except GLib.Error as exc:
            emit('status', text='Cancellation request failed; waiting for PackageKit: ' + str(exc)[:180])

    def request_cancel():
        if finished or cancel_pending[0]:
            return
        cancel_pending[0] = True
        send_cancel()

    def on_stdin(fd, condition):
        if condition & GLib.IO_IN:
            try:
                message = os.read(fd, 256)
                if b'CANCEL\n' in message:
                    request_cancel()
            except OSError:
                watch_active[0] = False
                return False
        if condition & (GLib.IO_HUP | GLib.IO_ERR):
            watch_active[0] = False
            return False
        return True

    def called(proxy, result):
        try:
            proxy.call_finish(result)
        except GLib.Error as exc:
            errors.append(str(exc)[:700])
            loop.quit()

    def final_timeout():
        grace_source[0] = None
        if not finished:
            errors.append('PackageKit cancellation not confirmed; package state may have changed')
            loop.quit()
        return False

    def timeout():
        timeout_pending[0] = False
        # Do not quit or kill the transaction worker at the initial timeout.
        # Request cancellation and keep waiting for Finished for 60 seconds.
        request_cancel()
        emit('status', text='Package operation taking too long; awaiting cancellation…')
        grace_source[0] = GLib.timeout_add_seconds(60, final_timeout)
        return False

    tx.connect('g-signal', on_signal)
    tx.connect('g-properties-changed', on_properties)
    watch_id = GLib.io_add_watch(0, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, on_stdin)
    timeout_id = GLib.timeout_add_seconds(360, timeout)
    method = 'InstallPackages' if action == 'install' else 'RemovePackages'
    args = (GLib.Variant('(tas)', (ONLY_TRUSTED, [package_id])) if action == 'install'
            else GLib.Variant('(tasbb)', (0, [package_id], False, False)))
    emit('status', text='Requesting system authorization…')
    try:
        tx.call(method, args, Gio.DBusCallFlags.NONE, 450000, None, called)
        emit('ready', text='Package operation started; cancellation can be requested.')
        loop.run()
    finally:
        if watch_active[0]:
            GLib.source_remove(watch_id)
        if timeout_pending[0]:
            GLib.source_remove(timeout_id)
        if grace_source[0] is not None:
            GLib.source_remove(grace_source[0])
    if errors:
        refuse('PackageKit: ' + '; '.join(errors))
    if not finished or int(finished[0][0]) != SUCCESS:
        refuse('PackageKit did not finish successfully; verify installed state')


def run(action, package, raw):
    if not transactions_available():
        refuse('Real transactions require an installed IULinux desktop or isolated live test session')
    if not PACKAGE_RE.fullmatch(package):
        refuse('Invalid package name')
    if len(raw.encode('utf-8')) > 100000:
        refuse('Preview payload too large to verify')
    try:
        previous = json.loads(raw)
    except (ValueError, TypeError):
        refuse('Invalid confirmation payload')
    emit('status', text='Rechecking package dependencies…')
    fresh = preview_install(package) if action == 'install' else preview_remove(package)
    identity = validate_plan(action, package, previous, fresh)
    if action == 'install' and installed(package):
        refuse('Package already installed; refresh the Store')
    if action == 'remove' and not installed(package):
        refuse('Package no longer installed; refresh the Store')
    emit('status', text='Verified unchanged package plan; starting transaction…')
    run_transaction(action, identity)
    desired = action == 'install'
    verify_result(action, fresh, installed_snapshot())
    emit('done', success=True, text=('Installation complete' if desired else 'Removal complete'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--action', choices=('install', 'remove'))
    parser.add_argument('--package')
    parser.add_argument('--approved-preview')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        assert not transactions_available() or os.geteuid() != 0
        print('[PASS] Transaction helper parsed and imported; no writes requested')
        return 0
    if not args.action or not args.package or not args.approved_preview:
        parser.error('Operation, package and preview required')
    try:
        run(args.action, args.package, args.approved_preview)
        return 0
    except (GLib.Error, RuntimeError, OSError, ValueError,
            subprocess.SubprocessError) as exc:
        explanation = str(exc)[:550]
        if args.package and PACKAGE_RE.fullmatch(args.package) and transactions_available():
            try:
                state = 'installed' if installed(args.package) else 'not installed'
                explanation += '; dpkg reports ' + state + ' now. Refresh before retrying.'
            except (OSError, RuntimeError, subprocess.SubprocessError):
                explanation += '; package state could not be verified'
        emit('done', success=False, text=explanation[:750])
        return 1


if __name__ == '__main__':
    sys.exit(main())
