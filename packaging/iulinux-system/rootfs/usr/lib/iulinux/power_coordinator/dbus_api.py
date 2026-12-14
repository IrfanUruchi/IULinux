"""D-Bus transport: root-only mutation via authenticated system bus credentials.

The package supplies a separate polkit-authenticated request executable.
"""
from dataclasses import asdict

BUS_NAME = 'org.iulinux.PowerCoordinator1'
OBJECT_PATH = '/org/iulinux/PowerCoordinator1'


def export(bus, coordinator, schedule):
    import dbus
    import dbus.service

    class AccessDenied(dbus.DBusException):
        _dbus_error_name = 'org.freedesktop.DBus.Error.AccessDenied'

    class RequestRejected(dbus.DBusException):
        _dbus_error_name = BUS_NAME + '.RequestRejected'

    def encode(state):
        values = asdict(state)
        values['generation'] = dbus.UInt64(values['generation'])
        return dbus.Dictionary(values, signature='sv')

    class Service(dbus.service.Object):
        def __init__(self):
            self.name = dbus.service.BusName(BUS_NAME, bus=bus, do_not_queue=True)
            super().__init__(self.name, OBJECT_PATH)
            coordinator.notify = lambda state: self.StateChanged(encode(state))

        def require_root(self, sender):
            # Use authenticated D-Bus credentials, never caller-supplied UID.
            if not sender or int(bus.get_unix_user(sender)) != 0:
                raise AccessDenied('administrator authorization required')

        @dbus.service.method(BUS_NAME, in_signature='', out_signature='a{sv}')
        def GetState(self):
            return encode(coordinator.reconcile())

        @dbus.service.method(BUS_NAME, in_signature='st', out_signature='t', sender_keyword='sender')
        def RequestProfile(self, profile, expected_generation, sender=None):
            self.require_root(sender)
            try:
                generation = coordinator.request(str(profile), int(expected_generation))
            except (ValueError, RuntimeError, OverflowError, OSError) as exc:
                raise RequestRejected('profile request rejected') from exc
            def run():
                coordinator.process(generation)
                return False
            schedule(run)
            return dbus.UInt64(generation)

        @dbus.service.signal(BUS_NAME, signature='a{sv}')
        def StateChanged(self, state):
            pass

    return Service()
