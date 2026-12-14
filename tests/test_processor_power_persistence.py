import copy
import importlib.machinery
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

HELPER = (
    ROOT
    / "packaging/iulinux-desktop/rootfs/usr/lib/iulinux"
    / "iulinux-processor-power-control"
)

loader = importlib.machinery.SourceFileLoader(
    "processor_persistence_test_helper", str(HELPER)
)

spec = importlib.util.spec_from_loader(loader.name, loader)
power = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = power
loader.exec_module(power)


class PersistentProcessorPolicyTests(unittest.TestCase):

    def setUp(self):
        self.machine_id = "synthetic-installation"

        self.report = {
            "capability_detected": True,
            "policy_match": True,
            "firmware_validated": True,
            "policy_status": "validated",
            "policy_id": "synthetic-policy",
            "effective_permissions": {
                "controls": True,
                "persistence": True,
            },
            "machine": {
                "sys_vendor": "Synthetic",
                "product_name": "Test computer",
                "board_name": "Test board",
                "bios_version": "TEST-1",
                "cpu_model": "Test CPU",
                "architecture": "x86_64",
            },
            "backend": {
                "backend_id": "intel-rapl-mmio",
                "semantics": "intel-rapl",
                "domain_name": "package-0",
            },
            "policy": {
                "status": "validated",
                "permissions": {
                    "controls": True,
                    "persistence": True,
                },
                "session_control": {
                    "development_enabled": True,
                    "persistence": False,
                    "custom": {
                        "pl1_w": {
                            "min": 10,
                            "max": 40,
                            "step": 5,
                            "max_source": "detected-role",
                        },
                        "pl2_w": {
                            "min": 20,
                            "max": 70,
                            "step": 5,
                            "max_source": "detected-role",
                        },
                    },
                },
            },
        }

        self.status = {
            "capability_detected": True,
            "selected_domain": {
                "backend_id": "intel-rapl-mmio",
                "semantics": "intel-rapl",
                "name": "package-0",
                "enabled": 1,
            },
            "control_ranges": {
                "pl1_w": {
                    "min_w": 10,
                    "max_w": 45,
                    "max_source": "selected-explicit-max",
                },
                "pl2_w": {
                    "min_w": 20,
                    "max_w": 75,
                    "max_source": "selected-explicit-max",
                },
            },
        }

    def build(self, pl1=25, pl2=50):
        return power.build_persistent_policy(
            self.report, self.status, self.machine_id,
            pl1, pl2
        )

    def validate(self, saved):
        return power.validate_persistent_policy(
            saved, self.report, self.status, self.machine_id
        )

    def test_serialized_policy_roundtrip(self):
        saved = json.loads(json.dumps(self.build()))
        self.assertEqual(
            self.validate(saved),
            {"pl1_w": 25, "pl2_w": 50}
        )

    def test_explicit_persistence_permission_required(self):
        self.report["effective_permissions"]["persistence"] = False
        with self.assertRaises(ValueError):
            self.build()

    def test_declared_permission_required(self):
        self.report["policy"]["permissions"]["persistence"] = False
        with self.assertRaises(ValueError):
            self.build()

    def test_experimental_policy_rejected(self):
        self.report["policy_status"] = "experimental"
        with self.assertRaises(ValueError):
            self.build()

    def test_unvalidated_firmware_rejected(self):
        self.report["firmware_validated"] = False
        with self.assertRaises(ValueError):
            self.build()

    def test_changed_installation_rejected(self):
        saved = self.build()
        self.machine_id = "different-installation"
        with self.assertRaises(ValueError):
            self.validate(saved)

    def test_changed_firmware_rejected(self):
        saved = self.build()
        self.report["machine"]["bios_version"] = "TEST-2"
        with self.assertRaises(ValueError):
            self.validate(saved)

    def test_changed_policy_rejected(self):
        saved = self.build()
        self.report["policy"]["session_control"]["custom"]["pl1_w"]["max"] = 35
        with self.assertRaises(ValueError):
            self.validate(saved)

    def test_changed_backend_rejected(self):
        saved = self.build()
        self.status["selected_domain"]["name"] = "package-1"
        with self.assertRaises(ValueError):
            self.validate(saved)

    def test_lower_hardware_ceiling_rejected(self):
        saved = self.build()
        self.status["control_ranges"]["pl1_w"]["max_w"] = 20
        with self.assertRaises(ValueError):
            self.validate(saved)

    def test_current_limit_not_boot_ceiling(self):
        self.status["control_ranges"]["pl1_w"]["max_source"] = (
            "current-role-limit"
        )
        with self.assertRaises(ValueError):
            self.build()

    def test_invalid_ordering_rejected(self):
        with self.assertRaises(ValueError):
            self.build(35, 25)

    def test_invalid_step_rejected(self):
        with self.assertRaises(ValueError):
            self.build(26, 50)

    def test_boolean_and_fractional_values_rejected(self):
        for value in (True, 25.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.build(value, 50)

    def test_unknown_fields_rejected(self):
        saved = self.build()
        saved["command"] = "invalid"
        with self.assertRaises(ValueError):
            self.validate(saved)

    def test_missing_hardware_identity_rejected(self):
        self.report["machine"]["board_name"] = ""
        with self.assertRaises(ValueError):
            self.build()

    def test_disabled_domain_rejected(self):
        self.status["selected_domain"]["enabled"] = 0
        with self.assertRaises(ValueError):
            self.build()

    def test_unknown_schema_rejected(self):
        saved = self.build()
        saved["schema_version"] = 2
        with self.assertRaises(ValueError):
            self.validate(saved)

    def test_policy_validation_does_not_mutate_inputs(self):
        report = copy.deepcopy(self.report)
        status = copy.deepcopy(self.status)
        saved = self.build()
        self.validate(saved)
        self.assertEqual(report, self.report)
        self.assertEqual(status, self.status)


if __name__ == "__main__":
    unittest.main()
