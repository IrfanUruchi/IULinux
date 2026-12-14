#!/usr/bin/python3
"""Read-only PackageKit install simulation for IULinux App Store.

Only CreateTransaction, Resolve (from resolver) and InstallPackages with
SIMULATE=4 are allowed. No APT or package-changing operations.
"""
import argparse
import json
import sys
import subprocess
from gi.repository import Gio, GLib
from packagekit_client import resolve, PACKAGE_RE, SERVICE, ROOT, TRANSACTION

SIMULATE = 4  # PackageKit TransactionFlag.SIMULATE, verified on a Dell Latitude 5420
ONLY_TRUSTED = 1 << 1
SUCCESS = 1


def preview_install(package):
    if not PACKAGE_RE.fullmatch(package):
        raise ValueError("Invalid package name")
    resolved = resolve(package, 25)
    choices = resolved["candidates"]
    if resolved["requires_selection"] or len(choices) != 1:
        raise RuntimeError("Package identity ambiguous or unavailable; preview refused")
    package_id = choices[0]["package_id"]
    parts = package_id.split(";")
    if len(parts) != 4 or parts[0] != package or not all(parts):
        raise RuntimeError("Invalid resolved package identity")
    # Running a preview against an installed identity is intentionally disallowed.
    # The GUI also exposes this action only when installed===false.
    if int(choices[0]["info_code"]) == 1:
        raise RuntimeError("PackageKit identifies the target as already installed")

    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    control = Gio.DBusProxy.new_sync(
        bus, Gio.DBusProxyFlags.NONE, None, SERVICE, ROOT, SERVICE, None)
    control.set_default_timeout(8000)
    path = control.call_sync(
        "CreateTransaction", None, Gio.DBusCallFlags.NONE, 8000, None).unpack()[0]
    if not isinstance(path, str) or not path.startswith("/"):
        raise RuntimeError("PackageKit returned an invalid transaction path")
    tx = Gio.DBusProxy.new_sync(
        bus, Gio.DBusProxyFlags.NONE, None,
        SERVICE, path, TRANSACTION, None)
    loop = GLib.MainLoop()
    packages = {}
    errors = []
    finished = []
    timed_out = [False]

    def add_row(info, identity, summary):
        if not isinstance(identity, str) or len(identity.split(";")) != 4:
            errors.append("Malformed simulated package identity")
            return
        if len(packages) >= 1000:
            errors.append("Simulation exceeds 1000 packages; review with system tools")
            return
        packages[identity] = {
            "info_code": int(info),
            "package_id": identity,
            "name": identity.split(";", 1)[0],
            "summary": str(summary)[:500],
        }

    def on_signal(_proxy, _sender, name, parameters):
        data = parameters.unpack()
        if name == "Package" and len(data) == 3:
            add_row(*data)
        elif name == "Packages" and data:
            for row in data[0]:
                if len(row) == 3:
                    add_row(*row)
        elif name == "ErrorCode":
            errors.append("PackageKit error: " + str(data)[:500])
        elif name == "Finished":
            finished.append(data)
            loop.quit()

    def on_called(proxy, result):
        try:
            proxy.call_finish(result)
        except GLib.Error as exc:
            errors.append("Simulation call failed: " + str(exc))
            loop.quit()

    def on_timeout():
        timed_out[0] = True
        errors.append("PackageKit simulation timed out")
        loop.quit()
        return False

    tx.connect("g-signal", on_signal)
    timer = GLib.timeout_add_seconds(50, on_timeout)
    try:
        # SIMULATE must never be zero: this is the ONLY InstallPackages call.
        tx.call(
            "InstallPackages",
            GLib.Variant("(tas)", (SIMULATE | ONLY_TRUSTED, [package_id])),
            Gio.DBusCallFlags.NONE, 35000, None, on_called)
        loop.run()
    finally:
        if not timed_out[0]:
            GLib.source_remove(timer)

    if errors:
        raise RuntimeError("; ".join(errors))
    if not finished or int(finished[0][0]) != SUCCESS:
        raise RuntimeError("PackageKit did not successfully finish the simulation")
    planned = list(packages.values())
    requested_rows = sum(row["name"] == package for row in planned)
    if requested_rows != 1:
        raise RuntimeError("Simulation did not identify the requested package exactly once")
    return {
        "schema_version": 1,
        "requested_package": package,
        "resolved_package_id": package_id,
        "action": "install",
        "simulated": True,
        "read_only": True,
        "package_count": len(planned),
        "additional_package_count": len(planned) - 1,
        "packages": planned,
        "size_known": False,
        "transaction_exit_code": int(finished[0][0]),
    }



# This helper is simulation-only; real removal belongs in the gated apply worker.
PK_INFO_INSTALLED = 1
PK_INFO_REMOVING = 13
PROTECTED_NAMES = frozenset({
    "apt", "dpkg", "sudo", "polkitd", "packagekit", "plasma-discover",
    "dolphin", "systemsettings", "sddm", "grub-common", "init", "bash",
    "coreutils", "libc6", "login", "passwd", "systemd", "systemd-sysv",
    "ubuntu-minimal", "ubuntu-standard", "ubuntu-desktop",
    "kwin-wayland", "kwin-x11", "kde-config-screenlocker", "layer-shell-qt",
    "ptyxis", "resources", "switcheroo-control", "pkexec", "xdg-terminal-exec",
    "network-manager", "dbus", "dbus-broker", "appstream", "gir1.2-appstream-1.0",
    "power-profiles-daemon", "tuned", "tuned-ppd", "udisks2", "fwupd",
    "unattended-upgrades", "ubuntu-keyring", "ca-certificates",
})
PROTECTED_PREFIXES = ("iulinux-", "linux-image-", "linux-modules-", "linux-generic",
                      "linux-headers-", "linux-firmware", "grub-", "shim-", "plasma-",
                      "kwin-", "systemd-", "packagekit-", "polkit-", "python3-pyside6.",
                      "qml6-module-", "nvidia-driver-", "nvidia-kernel-")


def _dpkg_status(package):
    result = subprocess.run(
        ["/usr/bin/dpkg-query", "-W",
         "-f=${Status}\t${Version}\t${Architecture}\t${Essential}\t${Protected}\t${Priority}", package],
        capture_output=True, text=True, timeout=7, check=False,
    )
    fields = result.stdout.rstrip("\n").split("\t")
    if result.returncode != 0 or len(fields) != 6:
        raise RuntimeError("Unable to verify installed dpkg identity")
    if fields[0] != "install ok installed" or not fields[1] or not fields[2]:
        raise RuntimeError("Package is not installed")
    if fields[3].strip().lower() == "yes" or fields[4].strip().lower() == "yes" or fields[5].strip().lower() in {"required", "important"}:
        raise RuntimeError("Essential, protected, required or important package cannot be removed")
    return fields[1], fields[2]


def preview_remove(package):
    if not PACKAGE_RE.fullmatch(package):
        raise ValueError("Invalid package name")
    if package in PROTECTED_NAMES or package.startswith(PROTECTED_PREFIXES):
        raise RuntimeError("This system component is protected by IULinux")
    version, architecture = _dpkg_status(package)
    resolved = resolve(package, 25)
    candidates = [
        c for c in resolved["candidates"]
        if c["name"] == package and int(c["info_code"]) == PK_INFO_INSTALLED
        and c["version"] == version and c["architecture"] == architecture
    ]
    if len(candidates) != 1:
        raise RuntimeError("Installed package identity is missing or ambiguous")
    package_id = candidates[0]["package_id"]
    if len(package_id.split(";")) != 4:
        raise RuntimeError("Invalid PackageKit package identity")

    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    control = Gio.DBusProxy.new_sync(
        bus, Gio.DBusProxyFlags.NONE, None, SERVICE, ROOT, SERVICE, None)
    path = control.call_sync(
        "CreateTransaction", None, Gio.DBusCallFlags.NONE, 8000, None).unpack()[0]
    if not isinstance(path, str) or not path.startswith("/"):
        raise RuntimeError("Invalid PackageKit transaction path")
    tx = Gio.DBusProxy.new_sync(
        bus, Gio.DBusProxyFlags.NONE, None, SERVICE, path, TRANSACTION, None)
    rows = {}
    errors = []
    finished = []
    timed_out = [False]
    loop = GLib.MainLoop()

    def record(info, identity, summary):
        if not isinstance(identity, str) or len(identity.split(";")) != 4:
            errors.append("Malformed simulated package identity")
            return
        if len(rows) > 1000:
            errors.append("Removal plan too large")
            return
        if int(info) != PK_INFO_REMOVING:
            errors.append("Unexpected action in removal plan")
        rows[identity] = {
            "info_code": int(info), "package_id": identity,
            "name": identity.split(";", 1)[0], "summary": str(summary)[:500],
        }

    def on_signal(_proxy, _sender, name, params):
        data = params.unpack()
        if name == "Package" and len(data) == 3:
            record(*data)
        elif name == "Packages" and data:
            for row in data[0]:
                if len(row) == 3:
                    record(*row)
        elif name == "ErrorCode":
            errors.append("PackageKit error: " + str(data)[:500])
        elif name == "Finished":
            finished.append(data)
            loop.quit()

    def on_called(proxy, result):
        try:
            proxy.call_finish(result)
        except GLib.Error as exc:
            errors.append("D-Bus removal simulation failed: " + str(exc))
            loop.quit()

    def on_timeout():
        timed_out[0] = True
        errors.append("Removal simulation timed out")
        loop.quit()
        return False

    tx.connect("g-signal", on_signal)
    timer_id = GLib.timeout_add_seconds(50, on_timeout)
    try:
        # Mandatory SIMULATE=4. Explicitly forbid dependency removals and autoremove.
        tx.call("RemovePackages",
            GLib.Variant("(tasbb)", (SIMULATE, [package_id], False, False)),
            Gio.DBusCallFlags.NONE, 35000, None, on_called)
        loop.run()
    finally:
        if not timed_out[0]:
            GLib.source_remove(timer_id)

    if errors:
        raise RuntimeError("; ".join(errors))
    if not finished or int(finished[0][0]) != SUCCESS:
        raise RuntimeError("Removal simulation did not finish successfully")
    if len(rows) != 1 or package_id not in rows:
        raise RuntimeError("Removal is not isolated to the selected package; refused")
    if _dpkg_status(package) != (version, architecture):
        raise RuntimeError("Installed package state unexpectedly changed")
    return {
        "schema_version": 1, "requested_package": package,
        "resolved_package_id": package_id, "action": "remove",
        "simulated": True, "read_only": True,
        "package_count": 1, "additional_package_count": 0,
        "packages": list(rows.values()), "size_known": False,
        "transaction_exit_code": int(finished[0][0]),
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--preview-install", metavar="PACKAGE")
    operation.add_argument("--preview-remove", metavar="PACKAGE")
    args = parser.parse_args()
    try:
        result = (preview_install(args.preview_install) if args.preview_install is not None
                  else preview_remove(args.preview_remove))
        # Apply the same plan validation before showing a confirmation.
        from packagekit_apply import validate_plan
        validate_plan(result["action"], result["requested_package"], result, result)
    except (GLib.Error, RuntimeError, ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        print("[ERROR] Preview unavailable: " + str(exc), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
