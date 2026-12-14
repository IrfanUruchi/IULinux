#!/usr/bin/python3
"""IULinux App Store — catalog and guarded PackageKit transactions."""

import json
import sys

from PySide6.QtCore import (
    QObject, Property, QProcess, QTimer,
    QUrl, Signal, Slot,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine


class CatalogBackend(QObject):
    resultsChanged = Signal()
    busyChanged = Signal()
    statusChanged = Signal()

    def __init__(self):
        super().__init__()

        self._results = json.dumps({
            "schema_version": 1,
            "results": [],
            "count": 0,
        })
        self._busy = False
        self._status = "Ready"
        self._pending = None
        self._timed_out = False

        self._process = QProcess(self)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)

        self._watchdog = QTimer(self)
        self._watchdog.setSingleShot(True)
        self._watchdog.setInterval(12000)
        self._watchdog.timeout.connect(self._on_timeout)

    @Property(str, notify=resultsChanged)
    def resultsJson(self):
        return self._results

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, notify=statusChanged)
    def statusText(self):
        return self._status

    def _set_busy(self, value):
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()

    def _set_status(self, value):
        if self._status != value:
            self._status = value
            self.statusChanged.emit()

    @Slot(str, str, bool, int)
    def search(self, query, category, installed_only, offset):
        query = query.strip()[:120]
        category = category.strip()
        offset = max(0, min(int(offset), 1000000))

        allowed = {
            "", "Graphics", "AudioVideo",
            "Office", "Development", "Education",
            "Game", "Network", "Utility",
        }

        if category not in allowed:
            category = ""

        if self._busy:
            self._pending = (query, category, bool(installed_only), offset)
            return

        self._start_query(query, category, bool(installed_only), offset)

    def _start_query(self, query, category, installed_only, offset):
        self._timed_out = False
        self._set_busy(True)
        self._set_status("Searching application catalog…")

        arguments = [
            "/usr/lib/iulinux/appstore/catalog.py",
            "--search", query,
            "--category", category,
            "--limit", "60",
            "--offset", str(offset),
        ]
        if installed_only:
            arguments.append("--installed-only")

        self._watchdog.start()
        self._process.start("/usr/bin/python3", arguments)

    def _on_timeout(self):
        self._timed_out = True
        self._process.kill()

    def _on_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._complete(
                None, "Catalog helper could not start."
            )

    def _on_finished(self, exit_code, exit_status):
        if self._timed_out:
            self._complete(
                None, "Catalog query timed out."
            )
            return

        if (
            exit_code != 0
            or exit_status != QProcess.ExitStatus.NormalExit
        ):
            self._complete(
                None, "Unable to read application catalog."
            )
            return

        output = bytes(
            self._process.readAllStandardOutput()
        ).decode("utf-8", errors="replace")

        try:
            data = json.loads(output)

            if (
                not isinstance(data, dict)
                or not isinstance(data.get("results"), list)
                or data.get("schema_version") != 1
            ):
                raise ValueError("Invalid catalog response")

            self._complete(data, None)

        except (ValueError, TypeError):
            self._complete(
                None, "Invalid application catalog response."
            )

    def _complete(self, data, error):
        self._watchdog.stop()

        pending = self._pending
        self._pending = None

        # Do not publish outdated results if a newer
        # search has already been requested.
        if pending is None:
            if error:
                self._results = json.dumps({"schema_version": 1, "results": [], "count": 0,
                                            "installed_state_available": False})
                self.resultsChanged.emit()
                self._set_status(error)
            else:
                self._results = json.dumps(
                    data, ensure_ascii=False
                )
                self.resultsChanged.emit()

                count = len(data["results"])
                total = data.get("total_count", count)
                start = data.get("offset", 0) + 1 if count else 0
                self._set_status(
                    f"Showing {start}–{start + count - 1} of {total} apps"
                )

        self._set_busy(False)

        if pending is not None:
            self._start_query(*pending)


class PackagePreviewBackend(QObject):
    """QProcess-isolated PackageKit simulation; never performs changes."""

    previewChanged = Signal()
    busyChanged = Signal()

    def __init__(self):
        super().__init__()
        self._preview = '{}'
        self._busy = False
        self._requested = ''
        self._action = 'install'
        self._timeout = False
        self._process = QProcess(self)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(90000)
        self._timer.timeout.connect(self._on_timeout)

    @Property(str, notify=previewChanged)
    def previewJson(self):
        return self._preview

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    def _set_busy(self, value):
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()

    def _set_result(self, data):
        self._preview = json.dumps(data, ensure_ascii=False)
        self.previewChanged.emit()

    @Slot(str)
    def previewInstall(self, package):
        self._start_preview(package, 'install')

    @Slot(str)
    def previewRemove(self, package):
        self._start_preview(package, 'remove')

    def _start_preview(self, package, action):
        if self._busy:
            return
        import re
        if not isinstance(package, str) or not re.fullmatch(r'[a-z0-9][a-z0-9+.-]{0,119}', package):
            self._set_result({'error': 'Invalid package name'})
            return
        self._requested = package
        self._action = action
        self._timeout = False
        self._set_result({'requested_package': package, 'action': action})
        self._set_busy(True)
        self._timer.start()
        self._process.start('/usr/bin/python3', [
            '/usr/lib/iulinux/appstore/packagekit_preview.py',
            '--preview-install' if action == 'install' else '--preview-remove', package,
        ])

    def _finish_error(self, reason):
        self._timer.stop()
        self._set_result({'requested_package': self._requested, 'action': self._action, 'error': reason[:400]})
        self._set_busy(False)

    def _on_timeout(self):
        self._timeout = True
        self._process.kill()
        self._finish_error('Preview timed out; no package changes requested')

    def _on_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._finish_error('PackageKit preview helper could not start')

    def _on_finished(self, code, status):
        if self._timeout:
            return
        self._timer.stop()
        if code != 0 or status != QProcess.ExitStatus.NormalExit:
            stderr = bytes(self._process.readAllStandardError()).decode('utf-8', errors='replace')
            self._finish_error(stderr.strip() or 'PackageKit simulation unavailable')
            return
        raw = bytes(self._process.readAllStandardOutput())
        if len(raw) > 800000:
            self._finish_error('Simulation result exceeds the allowed size')
            return
        try:
            data = json.loads(raw.decode('utf-8'))
            if (not isinstance(data, dict) or data.get('schema_version') != 1
                    or data.get('requested_package') != self._requested
                    or data.get('simulated') is not True or data.get('read_only') is not True
                    or data.get('action') != self._action
                    or not isinstance(data.get('packages'), list)
                    or data.get('package_count') != len(data['packages'])):
                raise ValueError('Invalid simulation response')
        except (ValueError, UnicodeError, TypeError):
            self._finish_error('Invalid PackageKit simulation response')
            return
        self._set_result(data)
        self._set_busy(False)


class PackageTransactionBackend(QObject):
    """GUI controller for confirmation-gated PackageKit worker."""
    transactionChanged = Signal()
    busyChanged = Signal()

    def __init__(self):
        super().__init__()
        self._busy = False
        self._transaction = json.dumps({'kind': 'idle'})
        self._buffer = ''
        self._process = QProcess(self)
        self._process.readyReadStandardOutput.connect(self._on_output)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)
        self._done = False
        self._terminal = None
        self._can_cancel = False
        self._cancel_requested = False
        self._overflowed = False
        from transaction_eligibility import live_guest, transactions_available
        self._live = live_guest()
        self._write_enabled = transactions_available()

    @Property(bool, constant=True)
    def liveGuest(self):
        return self._live

    @Property(bool, constant=True)
    def transactionsAvailable(self):
        return self._write_enabled

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(str, notify=transactionChanged)
    def transactionJson(self):
        return self._transaction

    @Property(bool, notify=busyChanged)
    def canCancel(self):
        return self._busy and self._can_cancel and not self._cancel_requested

    @Slot()
    def requestCancel(self):
        if not self.canCancel or self._process.state() != QProcess.ProcessState.Running:
            return
        if self._process.write(b'CANCEL\n') != len(b'CANCEL\n'):
            self._publish({'kind': 'status', 'text': 'Could not send cancellation request; waiting for PackageKit.'})
            return
        self._cancel_requested = True
        self._can_cancel = False
        self.busyChanged.emit()
        self._publish({'kind': 'status', 'text': 'Requesting cancellation; wait for the result.'})

    def _publish(self, event):
        self._transaction = json.dumps(event, ensure_ascii=False)
        self.transactionChanged.emit()

    @Slot(str, str, str)
    def execute(self, action, package, preview_json):
        import re
        if self._busy:
            return
        if not self._write_enabled:
            self._publish({'kind':'done','success':False,'text':'Real actions require an installed IULinux desktop or isolated live test session'})
            return
        if (action not in ('install', 'remove') or not isinstance(package, str)
                or not re.fullmatch(r'[a-z0-9][a-z0-9+.-]{0,119}', package)
                or not isinstance(preview_json, str) or len(preview_json.encode('utf-8')) > 100000):
            self._publish({'kind':'done','success':False,'text':'Invalid transaction request'})
            return
        self._done = False
        self._terminal = None
        self._can_cancel = False
        self._cancel_requested = False
        self._overflowed = False
        self._buffer = ''
        self._busy = True
        self.busyChanged.emit()
        self._publish({'kind':'status','text':'Validating transaction…'})
        self._process.start('/usr/bin/python3', [
            '/usr/lib/iulinux/appstore/packagekit_apply.py',
            '--action', action, '--package', package,
            '--approved-preview', preview_json,
        ])

    def _on_output(self):
        raw = bytes(self._process.readAllStandardOutput()).decode('utf-8', errors='replace')
        self._buffer += raw
        if len(self._buffer) > 160000:
            self._overflowed = True
            self._buffer = ''
            self._publish({'kind':'status','text':'Transaction output limit reached; waiting for final package state.'})
            return
        while '\n' in self._buffer:
            line, self._buffer = self._buffer.split('\n', 1)
            try:
                data = json.loads(line)
                if not isinstance(data, dict) or data.get('kind') not in ('ready','status','progress','done'):
                    continue
                if data.get('kind') == 'ready':
                    self._can_cancel = True
                    self.busyChanged.emit()
                    self._publish({'kind':'status','text':data.get('text','Package operation started')})
                    continue
                if data.get('kind') == 'done':
                    self._done = True
                    self._terminal = data
                    self._can_cancel = False
                    self.busyChanged.emit()
                    continue  # publish terminal result only once the worker exits
                self._publish(data)
            except (ValueError, TypeError):
                pass

    def _on_finished(self, code, status):
        self._on_output()
        if (self._done and not self._overflowed and self._terminal is not None
                and status == QProcess.ExitStatus.NormalExit
                and ((code == 0 and self._terminal.get('success') is True)
                     or (code != 0 and self._terminal.get('success') is False))):
            self._publish(self._terminal)
        else:
            stderr = bytes(self._process.readAllStandardError()).decode('utf-8', errors='replace')
            self._publish({'kind':'done','success':False,
                           'text':(stderr.strip() or 'Package operation was interrupted; verify installed state')[:700]})
        self._can_cancel = False
        self._busy = False
        self.busyChanged.emit()

    def _on_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._publish({'kind':'done','success':False,'text':'PackageKit transaction worker could not start'})
            self._done = True
            self._can_cancel = False
            self._busy = False
            self.busyChanged.emit()


def main():
    smoke = "--smoke-test" in sys.argv
    argv = [
        arg for arg in sys.argv
        if arg != "--smoke-test"
    ]

    app = QGuiApplication(argv)
    app.setApplicationName("IULinux App Store")
    app.setOrganizationName("IULinux")
    app.setDesktopFileName("com.iulinux.AppStore")

    backend = CatalogBackend()
    preview_backend = PackagePreviewBackend()
    transaction_backend = PackageTransactionBackend()
    engine = QQmlApplicationEngine()

    engine.rootContext().setContextProperty(
        "catalogBackend", backend
    )
    engine.rootContext().setContextProperty(
        "packagePreviewBackend", preview_backend
    )
    engine.rootContext().setContextProperty(
        "packageTransactionBackend", transaction_backend
    )

    engine.load(QUrl.fromLocalFile(
        "/usr/lib/iulinux/appstore/Main.qml"
    ))

    if not engine.rootObjects():
        print("[FAIL] Store QML could not load",
              file=sys.stderr)
        return 1

    if smoke:
        print("[PASS] Store QML loaded", flush=True)

        def check_result():
            if backend.busy:
                return

            data = json.loads(backend.resultsJson)

            if data.get("results"):
                selected = engine.rootObjects()[0].property("selectedId")
                expected = data["results"][0]["id"]
                if selected != expected:
                    print(
                        f"[FAIL] Selection mismatch: {selected!r} != {expected!r}",
                        flush=True
                    )
                    app.exit(4)
                    return
                print("[PASS] Initial selection matches details", flush=True)
                print(
                    "[PASS] Async catalog results delivered",
                    flush=True
                )
                app.exit(0)
            else:
                print(
                    "[FAIL] No catalog results: "
                    + backend.statusText,
                    flush=True
                )
                app.exit(2)

        backend.busyChanged.connect(check_result)
        QTimer.singleShot(0, check_result)

        def smoke_timeout():
            print("[FAIL] Store smoke-test timeout",
                  flush=True)
            app.exit(3)

        QTimer.singleShot(15000, smoke_timeout)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
