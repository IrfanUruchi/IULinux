import importlib.machinery
import importlib.util
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import Mock, patch

import test_processor_power_persistence as foundation

ROOT = Path(__file__).resolve().parents[1]

RELATIVE = (
    "usr/lib/iulinux/"
    "iulinux-processor-power-persistence"
)

HELPER = ROOT / "packaging/iulinux-desktop/rootfs" / RELATIVE

loader = importlib.machinery.SourceFileLoader(
    "processor_authorization_test", str(HELPER)
)

spec = importlib.util.spec_from_loader(loader.name, loader)

auth = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = auth
loader.exec_module(auth)

power = foundation.power


class ProcessorAuthorizationTests(unittest.TestCase):

    def setUp(self):
        self.fixture = (
            foundation.PersistentProcessorPolicyTests()
        )
        self.fixture.setUp()

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = Path(self.temp.name)
        self.owner = os.geteuid()

        self.path = (
            self.directory / power.PERSISTENT_POLICY_NAME
        )

        self.lockpath = (
            self.directory / power.PERSISTENT_POLICY_LOCK
        )

        self.reports = Mock(
            return_value=(
                self.fixture.report,
                self.fixture.status,
            )
        )

        self.identity = Mock(
            return_value=self.fixture.machine_id
        )

        self.opener = Mock(
            side_effect=lambda: os.open(
                self.directory,
                os.O_RDONLY | os.O_DIRECTORY,
            )
        )

    def execute(self, *args):
        return auth.execute(
            list(args),
            power=power,
            owner=self.owner,
            open_directory=self.opener,
            reports=self.reports,
            machine_identity=self.identity,
        )

    def save(self):
        return self.execute("save", "25", "50")

    def test_nonroot_rejected_before_control_loading(self):
        with patch.object(
            auth.os, "geteuid", return_value=1000
        ), patch.object(auth, "load_control") as load:

            self.assertEqual(
                auth.main(["save", "25", "50"]), 77
            )

            load.assert_not_called()

    def test_invalid_operations_rejected_before_io(self):
        for args in (
            (),
            ("apply", "25", "50"),
            ("save", "25"),
            ("save", "25", "50", "/tmp/policy"),
            ("save", "-1", "50"),
            ("save", "25.5", "50"),
            ("save", "0", "50"),
            ("save", "100", "50"),
            ("save", "99999", "99999"),
            ("revoke", "extra"),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    self.execute(*args)

        self.opener.assert_not_called()
        self.reports.assert_not_called()

    def test_save_returns_no_hardware_application(self):
        result = self.save()

        self.assertEqual(result, {
            "status": "saved",
            "pl1_w": 25,
            "pl2_w": 50,
            "hardware_applied": False,
        })

        self.assertTrue(self.path.is_file())
        self.reports.assert_called_once()
        self.identity.assert_called_once()

    def test_experimental_policy_cannot_save(self):
        self.fixture.report["policy_status"] = "experimental"

        with self.assertRaises(ValueError):
            self.save()

        self.assertFalse(self.path.exists())

    def test_revoke_absent_requires_no_hardware(self):
        self.assertEqual(
            self.execute("revoke"),
            {
                "status": "absent",
                "hardware_applied": False,
            }
        )

        self.reports.assert_not_called()
        self.identity.assert_not_called()

    def test_revoke_stale_policy_without_hardware(self):
        self.save()

        self.reports.reset_mock()
        self.identity.reset_mock()

        self.reports.side_effect = RuntimeError(
            "Hardware unavailable"
        )

        self.fixture.report["machine"]["bios_version"] = (
            "CHANGED"
        )

        result = self.execute("revoke")

        self.assertEqual(result["status"], "revoked")
        self.assertFalse(result["hardware_applied"])
        self.assertFalse(self.path.exists())

        self.reports.assert_not_called()
        self.identity.assert_not_called()

    def test_revoke_malformed_safe_record(self):
        self.path.write_text("{broken")
        self.path.chmod(0o600)

        self.assertEqual(
            self.execute("revoke")["status"],
            "revoked"
        )

        self.assertFalse(self.path.exists())

    def test_revoke_symlink_refused(self):
        target = self.directory / "target"
        target.write_text("preserved")
        self.path.symlink_to(target)

        with self.assertRaises(ValueError):
            self.execute("revoke")

        self.assertTrue(self.path.is_symlink())
        self.assertEqual(target.read_text(), "preserved")

    def test_revoke_concurrent_operation_refused(self):
        self.save()

        fd = self.opener()

        try:
            lock = power.acquire_policy_store_lock(
                fd, self.owner
            )

            try:
                with self.assertRaises(BlockingIOError):
                    self.execute("revoke")
            finally:
                os.close(lock)

        finally:
            os.close(fd)

        self.assertTrue(self.path.exists())

    def test_private_lock_metadata(self):
        self.save()

        info = self.lockpath.stat()

        self.assertEqual(
            stat.S_IMODE(info.st_mode), 0o600
        )

        self.assertEqual(info.st_uid, self.owner)
        self.assertEqual(info.st_nlink, 1)
        self.assertEqual(info.st_size, 0)

    def test_lock_symlink_refused(self):
        target = self.directory / "target"
        target.write_text("preserved")
        self.lockpath.symlink_to(target)

        with self.assertRaises(OSError):
            self.save()

        self.assertEqual(target.read_text(), "preserved")
        self.assertFalse(self.path.exists())

    def test_lock_wrong_mode_refused(self):
        self.lockpath.touch()
        self.lockpath.chmod(0o644)

        with self.assertRaises(ValueError):
            self.save()

        self.assertFalse(self.path.exists())

    def test_polkit_and_package_contract(self):
        relative = (
            "usr/share/polkit-1/actions/"
            "com.iulinux.processor-power-persistence.policy"
        )

        path = (
            ROOT / "packaging/iulinux-desktop/rootfs"
            / relative
        )

        action = ET.parse(path).getroot().find("action")

        self.assertEqual(
            action.attrib["id"],
            "com.iulinux.processor-power.persistence"
        )

        self.assertEqual(
            action.findtext("defaults/allow_active"),
            "auth_admin"
        )

        self.assertEqual(
            action.findtext("defaults/allow_any"),
            "no"
        )

        self.assertEqual(
            action.findtext("defaults/allow_inactive"),
            "no"
        )

        annotations = {
            item.attrib["key"]: item.text
            for item in action.findall("annotate")
        }

        self.assertEqual(
            annotations["org.freedesktop.policykit.exec.path"],
            "/" + RELATIVE
        )

        self.assertEqual(
            path.read_bytes(),
            (ROOT / "overlay" / relative).read_bytes()
        )

        self.assertEqual(
            HELPER.read_bytes(),
            (ROOT / "overlay" / RELATIVE).read_bytes()
        )

        self.assertEqual(
            stat.S_IMODE(HELPER.stat().st_mode),
            0o755
        )

    def test_real_unprivileged_cli_rejected(self):
        self.assertNotEqual(os.geteuid(), 0)

        result = subprocess.run(
            [
                sys.executable, "-I", str(HELPER),
                "save", "25", "50",
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )

        self.assertEqual(result.returncode, 77)

        self.assertIn(
            "Administrator authorization required",
            result.stderr
        )


if __name__ == "__main__":
    unittest.main()
