import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import test_processor_power_persistence as foundation

power = foundation.power


class ProcessorRestorationTests(unittest.TestCase):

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
            os.O_RDONLY | os.O_DIRECTORY,
        )

        self.addCleanup(os.close, self.fd)

        self.path = (
            self.directory / power.PERSISTENT_POLICY_NAME
        )

        self.token = "synthetic-exclusive-owner"

        self.reports = Mock(
            side_effect=lambda: (
                self.fixture.report,
                self.fixture.status,
            )
        )

        self.identity = Mock(
            side_effect=lambda: self.fixture.machine_id
        )

        self.authority = Mock(
            side_effect=lambda: self.token
        )

        self.writer = Mock(
            side_effect=self.write_pair
        )

        self.set_observed(15, 30)

    def set_observed(self, pl1, pl2):
        ranges = self.fixture.status["control_ranges"]

        ranges["pl1_w"]["current_w"] = pl1
        ranges["pl2_w"]["current_w"] = pl2

    def write_pair(self, pair, token):
        self.assertEqual(token, self.token)

        self.set_observed(
            pair["pl1_w"],
            pair["pl2_w"],
        )

    def save(self):
        return power.store_persistent_policy(
            self.fd,
            self.owner,
            self.fixture.report,
            self.fixture.status,
            self.fixture.machine_id,
            25,
            50,
        )

    def restore(self):
        return power.restore_persistent_transaction(
            self.fd,
            self.owner,
            reports=self.reports,
            machine_identity=self.identity,
            authority=self.authority,
            apply=self.writer,
        )

    def test_absent_policy_never_discovers_or_writes(self):
        result = self.restore()

        self.assertEqual(
            result["status"], "not-enrolled"
        )

        self.assertFalse(result["write_attempted"])
        self.authority.assert_not_called()
        self.reports.assert_not_called()
        self.identity.assert_not_called()
        self.writer.assert_not_called()

    def test_valid_restore_requires_fresh_readback(self):
        self.save()
        original = self.path.read_bytes()

        result = self.restore()

        self.assertEqual(result, {
            "status": "applied",
            "write_attempted": True,
            "hardware_verified": True,
            "pl1_w": 25,
            "pl2_w": 50,
        })

        self.assertEqual(self.reports.call_count, 2)

        self.writer.assert_called_once_with(
            {"pl1_w": 25, "pl2_w": 50},
            self.token,
        )

        self.assertEqual(
            self.path.read_bytes(), original
        )

    def test_already_applied_never_writes(self):
        self.save()
        self.set_observed(25, 50)

        result = self.restore()

        self.assertEqual(
            result["status"], "already-applied"
        )

        self.assertTrue(result["hardware_verified"])
        self.assertFalse(result["write_attempted"])
        self.assertEqual(self.reports.call_count, 2)

        self.writer.assert_not_called()

    def test_changed_firmware_rejected_before_write(self):
        self.save()

        self.fixture.report["machine"]["bios_version"] = (
            "CHANGED"
        )

        with self.assertRaises(ValueError):
            self.restore()

        self.writer.assert_not_called()

    def test_changed_backend_rejected_before_write(self):
        self.save()

        self.fixture.status["selected_domain"]["name"] = (
            "package-1"
        )

        with self.assertRaises(ValueError):
            self.restore()

        self.writer.assert_not_called()

    def test_missing_authority_rejected_before_write(self):
        self.save()
        self.token = None

        with self.assertRaises(RuntimeError):
            self.restore()

        self.reports.assert_not_called()
        self.writer.assert_not_called()

    def test_authority_change_during_discovery(self):
        self.save()

        self.authority.side_effect = [
            "owner-A",
            "owner-A",
            "owner-B",
        ]

        with self.assertRaises(RuntimeError):
            self.restore()

        self.writer.assert_not_called()

    def test_invalid_initial_readback_rejected(self):
        self.save()
        self.set_observed(True, 50)

        with self.assertRaises(ValueError):
            self.restore()

        self.writer.assert_not_called()

    def test_firmware_overwrite_never_reports_success(self):
        self.save()

        def overwritten(pair, token):
            self.set_observed(15, 30)

        self.writer.side_effect = overwritten

        result = self.restore()

        self.assertEqual(result, {
            "status": "uncertain",
            "write_attempted": True,
            "hardware_verified": False,
        })

        self.writer.assert_called_once()

    def test_write_failure_never_retried(self):
        self.save()

        self.writer.side_effect = OSError(
            "Synthetic partial-write failure"
        )

        result = self.restore()

        self.assertEqual(
            result["status"], "uncertain"
        )

        self.assertTrue(result["write_attempted"])
        self.assertFalse(result["hardware_verified"])
        self.writer.assert_called_once()

        # Failure must release the synchronization lock.
        self.assertTrue(
            power.revoke_persistent_policy(
                self.fd, self.owner
            )
        )

    def test_helper_system_exit_is_uncertain(self):
        self.save()
        self.writer.side_effect = SystemExit(1)

        result = self.restore()

        self.assertEqual(
            result["status"], "uncertain"
        )

        self.assertFalse(result["hardware_verified"])
        self.writer.assert_called_once()

    def test_owner_change_after_write_is_uncertain(self):
        self.save()

        def change_owner(pair, token):
            self.write_pair(pair, token)
            self.token = "different-owner"

        self.writer.side_effect = change_owner

        result = self.restore()

        self.assertEqual(
            result["status"], "uncertain"
        )

        self.assertFalse(result["hardware_verified"])
        self.writer.assert_called_once()

    def test_policy_change_after_write_is_uncertain(self):
        self.save()

        def change_policy(pair, token):
            self.write_pair(pair, token)

            self.fixture.report[
                "effective_permissions"
            ]["persistence"] = False

        self.writer.side_effect = change_policy

        result = self.restore()

        self.assertEqual(
            result["status"], "uncertain"
        )

        self.assertFalse(result["hardware_verified"])
        self.writer.assert_called_once()

    def test_revocation_cannot_race_with_restore(self):
        self.save()

        def attempt_revocation(pair, token):
            with self.assertRaises(BlockingIOError):
                power.revoke_persistent_policy(
                    self.fd, self.owner
                )

            self.write_pair(pair, token)

        self.writer.side_effect = attempt_revocation

        result = self.restore()

        self.assertEqual(result["status"], "applied")

        self.assertTrue(
            power.revoke_persistent_policy(
                self.fd, self.owner
            )
        )

        self.writer.reset_mock()

        self.assertEqual(
            self.restore()["status"],
            "not-enrolled",
        )

        self.writer.assert_not_called()

    def test_second_restore_is_idempotent(self):
        self.save()

        self.assertEqual(
            self.restore()["status"], "applied"
        )

        self.assertEqual(
            self.restore()["status"],
            "already-applied",
        )

        self.writer.assert_called_once()


if __name__ == "__main__":
    unittest.main()
