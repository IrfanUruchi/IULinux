#!/usr/bin/python3
"""IULinux PackageKit identity resolver, deliberately read-only.

Allowed D-Bus methods: CreateTransaction and Resolve. No APT subprocesses,
InstallPackages, RemovePackages, RefreshCache or UpdatePackages calls.
Use only actual returned identities; never assume the first candidate is safe.
"""

import argparse
import json
import re
import sys
from gi.repository import Gio, GLib

SERVICE = "org.freedesktop.PackageKit"
ROOT = "/org/freedesktop/PackageKit"
TRANSACTION = SERVICE + ".Transaction"
PACKAGE_RE = re.compile(r"[a-z0-9][a-z0-9+.-]{0,119}\Z")
EXIT_SUCCESS = 1  # PackageKit exit enum: success


def resolve(package, timeout_seconds=25):
    if not PACKAGE_RE.fullmatch(package):
        raise ValueError("Invalid distribution package name")
    if not 5 <= timeout_seconds <= 40:
        raise ValueError("Timeout outside allowed range")

    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    control = Gio.DBusProxy.new_sync(
        bus, Gio.DBusProxyFlags.NONE, None,
        SERVICE, ROOT, SERVICE, None,
    )
    control.set_default_timeout(8000)
    path = control.call_sync(
        "CreateTransaction", None, Gio.DBusCallFlags.NONE, 8000, None
    ).unpack()[0]
    if not isinstance(path, str) or not path.startswith("/"):
        raise RuntimeError("PackageKit returned an invalid transaction path")

    tx = Gio.DBusProxy.new_sync(
        bus, Gio.DBusProxyFlags.NONE, None,
        SERVICE, path, TRANSACTION, None,
    )
    loop = GLib.MainLoop()
    matches = {}
    errors = []
    finished = []
    timed_out = [False]

    def record(info, package_id, summary):
        if not isinstance(package_id, str):
            return
        segments = package_id.split(";")
        if len(segments) != 4 or segments[0] != package:
            return
        matches[package_id] = {
            "package_id": package_id,
            "name": segments[0],
            "version": segments[1],
            "architecture": segments[2],
            "source": segments[3],
            "info_code": int(info),
            "summary": str(summary),
        }

    def on_signal(_proxy, _sender, signal_name, parameters):
        data = parameters.unpack()
        if signal_name == "Package" and len(data) == 3:
            record(*data)
        elif signal_name == "Packages" and data:
            for row in data[0]:
                if len(row) == 3:
                    record(*row)
        elif signal_name == "ErrorCode":
            errors.append(str(data))
        elif signal_name == "Finished":
            finished.append(data)
            loop.quit()

    tx.connect("g-signal", on_signal)

    def on_called(proxy, result):
        try:
            proxy.call_finish(result)
        except GLib.Error as exc:
            errors.append("Resolve D-Bus error: " + str(exc))
            loop.quit()

    def on_timeout():
        timed_out[0] = True
        errors.append("Resolution timed out")
        loop.quit()
        return False

    timeout_id = GLib.timeout_add_seconds(timeout_seconds, on_timeout)
    try:
        tx.call(
            "Resolve", GLib.Variant("(tas)", (0, [package])),
            Gio.DBusCallFlags.NONE, 15000, None, on_called,
        )
        loop.run()
    finally:
        if not timed_out[0]:
            GLib.source_remove(timeout_id)

    if errors:
        raise RuntimeError("; ".join(errors))
    if not finished:
        raise RuntimeError("Resolution did not finish")
    exit_code, runtime_ms = finished[0]
    if int(exit_code) != EXIT_SUCCESS:
        raise RuntimeError("PackageKit resolution failed, exit=" + str(exit_code))

    candidates = list(matches.values())
    return {
        "schema_version": 1,
        "backend": "PackageKit",
        "requested_package": package,
        "candidates": candidates,
        "candidate_count": len(candidates),
        "requires_selection": len(candidates) != 1,
        "transaction_exit_code": int(exit_code),
        "transaction_duration_ms": int(runtime_ms),
        "read_only": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resolve", required=True, metavar="PACKAGE")
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args()
    try:
        data = resolve(args.resolve, args.timeout)
    except (GLib.Error, RuntimeError, ValueError, OSError) as exc:
        print("[ERROR] PackageKit: " + str(exc), file=sys.stderr)
        return 1
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
