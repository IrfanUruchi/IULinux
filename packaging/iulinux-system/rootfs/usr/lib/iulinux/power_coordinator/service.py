"""Opt-in system bus service. No service masking or firmware writes at startup."""
import sys
from pathlib import Path
# The systemd unit runs Python in isolated mode; only package-owned code is loaded.
sys.path.insert(0, '/usr/lib/iulinux/power_coordinator')


def main():
    import os
    import dbus
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib
    from coordinator import Coordinator, Journal
    from dbus_api import export
    from native_adapters import DBusTransport
    from direct_backend import DirectBackend
    if os.geteuid() != 0:
        raise RuntimeError('system coordinator must run as root')
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SystemBus()
    backend = DirectBackend(DBusTransport(bus))
    # No bus name or write authority until the initial read-only gate succeeds.
    backend.snapshot()
    journal = Journal(Path('/var/lib/iulinux-power-coordinator'))
    try:
        coordinator = Coordinator(journal, backend)
        service = export(bus, coordinator, GLib.idle_add)
        loop = GLib.MainLoop()
        def reconcile():
            try:
                coordinator.reconcile()
            except Exception:
                loop.quit()
                return False
            return True
        GLib.timeout_add_seconds(5, reconcile)
        loop.run()
    finally:
        journal.close()


if __name__ == '__main__':
    main()
