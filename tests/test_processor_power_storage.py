import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_processor_power_persistence as foundation

power = foundation.power


class PersistentProcessorStorageTests(unittest.TestCase):

    def setUp(self):
        self.fixture = (
            foundation.PersistentProcessorPolicyTests()
        )
        self.fixture.setUp()

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.directory = Path(self.temp.name)
        self.owner = os.geteuid()

        self.fd = os.open(
            self.directory,
            os.O_RDONLY | os.O_DIRECTORY
        )

        self.addCleanup(os.close, self.fd)

        self.path = (
            self.directory /
            power.PERSISTENT_POLICY_NAME
        )

    def save(self, pl1=25, pl2=50):
        return power.store_persistent_policy(
            self.fd,
            self.owner,
            self.fixture.report,
            self.fixture.status,
            self.fixture.machine_id,
            pl1,
            pl2,
        )

    def load(self):
        return power.load_authorized_persistent_policy(
            self.fd,
            self.owner,
            self.fixture.report,
            self.fixture.status,
            self.fixture.machine_id,
        )

    def test_absent_policy_is_not_enrolled(self):
        self.assertIsNone(self.load())

    def test_durable_record_roundtrip(self):
        saved = self.save()

        self.assertEqual(
            json.loads(self.path.read_text()),
            saved
        )

        self.assertEqual(
            stat.S_IMODE(self.path.stat().st_mode),
            0o600
        )

        self.assertEqual(
            self.path.stat().st_uid, self.owner
        )

        self.assertEqual(
            self.load(),
            {"pl1_w": 25, "pl2_w": 50}
        )

    def test_atomic_replacement(self):
        self.save()
        old_inode = self.path.stat().st_ino

        self.save(30, 55)

        self.assertNotEqual(
            old_inode,
            self.path.stat().st_ino
        )

        self.assertEqual(
            self.load(),
            {"pl1_w": 30, "pl2_w": 55}
        )

        self.assertEqual(
            set(self.directory.iterdir()),
            {
                self.path,
                self.directory / power.PERSISTENT_POLICY_LOCK,
            }
        )

    def test_invalid_candidate_preserves_previous_record(self):
        self.save()
        original = self.path.read_bytes()

        with self.assertRaises(ValueError):
            self.save(60, 50)

        self.assertEqual(
            self.path.read_bytes(), original
        )

    def test_firmware_change_invalidates_stored_policy(self):
        self.save()

        self.fixture.report["machine"]["bios_version"] = (
            "CHANGED"
        )

        with self.assertRaises(ValueError):
            self.load()

    def test_symlink_refused(self):
        target = self.directory / "target"
        target.write_text("untouched")
        self.path.symlink_to(target)

        with self.assertRaises(OSError):
            self.load()

        with self.assertRaises(OSError):
            self.save()

        self.assertTrue(self.path.is_symlink())
        self.assertEqual(target.read_text(), "untouched")

    def test_hardlink_refused(self):
        self.save()

        target = self.directory / "other-link"
        os.link(self.path, target)

        original = target.read_bytes()

        with self.assertRaises(ValueError):
            self.load()

        with self.assertRaises(ValueError):
            self.save()

        self.assertEqual(target.read_bytes(), original)

    def test_unsafe_file_permissions_refused(self):
        self.save()
        self.path.chmod(0o644)

        with self.assertRaises(ValueError):
            self.load()

        with self.assertRaises(ValueError):
            self.save()

    def test_unsafe_directory_or_owner_refused(self):
        self.directory.chmod(0o777)

        with self.assertRaises(ValueError):
            self.save()

        self.directory.chmod(0o700)

        with self.assertRaises(ValueError):
            power.read_policy_record(
                self.fd, self.owner + 1
            )

    def test_malformed_and_duplicate_json_refused(self):
        for payload in (
            b"{",
            b'{"schema_version":1,"schema_version":1}',
        ):
            with self.subTest(payload=payload):
                self.path.write_bytes(payload)
                self.path.chmod(0o600)

                with self.assertRaises(ValueError):
                    self.load()

                with self.assertRaises(ValueError):
                    self.save()

                self.assertEqual(
                    self.path.read_bytes(), payload
                )

    def test_oversized_and_nonregular_file_refused(self):
        self.path.write_bytes(b"x" * 4097)
        self.path.chmod(0o600)

        with self.assertRaises(ValueError):
            self.load()

        self.path.unlink()
        os.mkfifo(self.path, 0o600)

        with self.assertRaises(ValueError):
            self.load()

    def test_failed_publication_preserves_original(self):
        self.save()
        original = self.path.read_bytes()

        with patch.object(
            power.os,
            "replace",
            side_effect=OSError("Injected rename failure"),
        ):
            with self.assertRaises(OSError):
                self.save(30, 55)

        self.assertEqual(
            self.path.read_bytes(), original
        )

        self.assertEqual(
            set(self.directory.iterdir()),
            {
                self.path,
                self.directory / power.PERSISTENT_POLICY_LOCK,
            }
        )

    def test_concurrent_storage_operation_refused(self):
        lock = power.acquire_policy_store_lock(
            self.fd, self.owner
        )

        try:
            with self.assertRaises(BlockingIOError):
                self.save()

        finally:
            os.close(lock)

        self.assertIsNotNone(self.save())


if __name__ == "__main__":
    unittest.main()
