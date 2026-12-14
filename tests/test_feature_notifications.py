"""Feature announcements: no Qt session, notification daemon or network needed."""
import ast
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "packaging/iulinux-desktop/rootfs/usr/lib/iulinux/settings/main.py"


class FeatureTests(unittest.TestCase):
    def setUp(self):
        source = next(n for n in ast.parse(MAIN.read_text()).body
                      if isinstance(n, ast.ClassDef) and n.name == "SystemBackend")
        names = {"featureNotificationsEnabled", "setFeatureNotificationsEnabled", "notifyNewFeatures"}
        body = []
        for node in source.body:
            if isinstance(node, ast.FunctionDef) and node.name in names:
                node.decorator_list = ([ast.Name(id="property", ctx=ast.Load())]
                                       if node.name == "featureNotificationsEnabled" else [])
                body.append(node)
            elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in
                      {"_FEATURE_ANNOUNCEMENT", "_FEATURE_TEXT"} for t in node.targets):
                body.append(node)
        source.body = body
        source.bases = [ast.Name(id="object", ctx=ast.Load())]
        self.os = Mock()
        self.os.geteuid.return_value = 1000
        self.os.access.return_value = True
        self.process = Mock()
        self.process.startDetached.return_value = (True, 123)
        self.settings = Mock()
        self.settings.status.return_value = 0
        self.values = {}
        self.settings.value.side_effect = lambda key, default: self.values.get(key, default)
        self.settings.setValue.side_effect = self.values.__setitem__
        self.settings.remove.side_effect = lambda key: self.values.pop(key, None)
        qt = Mock()
        qt.Status.NoError = 0
        ns = {"os": self.os, "QProcess": self.process, "QSettings": qt}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[source], type_ignores=[])), str(MAIN), "exec"), ns)
        self.backend = ns["SystemBackend"]()
        self.backend._featureSettings = lambda: self.settings
        self.backend.featureNotificationsChanged = Mock()
        self.backend._set_error = Mock()

    def test_default_off(self):
        self.backend.notifyNewFeatures()
        self.process.startDetached.assert_not_called()

    def test_opt_in_deduplicates(self):
        self.backend.setFeatureNotificationsEnabled(True)
        self.backend.notifyNewFeatures()
        self.process.startDetached.assert_called_once()
        self.assertTrue(self.backend.featureNotificationsEnabled)
        self.assertEqual(self.process.startDetached.call_args.args[0], "/usr/bin/notify-send")

    def test_opt_out(self):
        self.values["enabled"] = True
        self.backend.setFeatureNotificationsEnabled(False)
        self.backend.notifyNewFeatures()
        self.process.startDetached.assert_not_called()

    def test_new_id_announces(self):
        self.backend.setFeatureNotificationsEnabled(True)
        self.backend._FEATURE_ANNOUNCEMENT = "next-feature"
        self.backend.notifyNewFeatures()
        self.assertEqual(self.process.startDetached.call_count, 2)

    def test_missing_notifier(self):
        self.os.access.return_value = False
        self.backend.setFeatureNotificationsEnabled(True)
        self.process.startDetached.assert_not_called()
        self.assertEqual(self.values, {"enabled": True})

    def test_failed_launch_releases_reservation(self):
        self.process.startDetached.return_value = (False, 0)
        self.backend.setFeatureNotificationsEnabled(True)
        self.assertEqual(self.values, {"enabled": True})

    def test_settings_error_blocks(self):
        self.settings.status.return_value = 1
        self.backend.setFeatureNotificationsEnabled(True)
        self.process.startDetached.assert_not_called()
        self.backend._set_error.assert_called_once()

    def test_root_never_notifies(self):
        self.os.geteuid.return_value = 0
        self.backend.setFeatureNotificationsEnabled(True)
        self.backend.notifyNewFeatures()
        self.process.startDetached.assert_not_called()
        self.assertEqual(self.values, {})


if __name__ == "__main__":
    unittest.main()
