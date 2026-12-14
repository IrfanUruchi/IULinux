"""Synthetic field regression; never access live hardware."""

import ast
import copy
import json
import math
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

DESKTOP = (
    ROOT / "packaging/iulinux-desktop/rootfs"
)

LIB = DESKTOP / "usr/lib/iulinux"

DB = json.loads((
    DESKTOP /
    "usr/share/iulinux/processor-power/policies.json"
).read_text())

POLICY = next(
    p for p in DB["policies"]
    if p["id"] ==
    "asus-rog-g615lm-ultra9-275hx-intel-rapl-mmio"
)

detector = runpy.run_path(
    str(LIB / "iulinux-processor-power-status")
)

writer = runpy.run_path(
    str(LIB / "iulinux-processor-power-control")
)

policy_api = runpy.run_path(
    str(LIB / "iulinux-processor-power-policy")
)


def domain(backend, pl1, pl2, maximum):

    return {
        "backend_id": backend,
        "backend_name": backend,
        "name": "package-0",
        "path": "/synthetic/" + backend,
        "semantics": "intel-rapl",
        "enabled": 1,
        "constraints": [
            {
                "index": 0,
                "role": "sustained",
                "power_limit_w": pl1,
                "max_power_w": maximum,
                "min_power_w": None,
            },
            {
                "index": 1,
                "role": "short-term",
                "power_limit_w": pl2,
                "max_power_w": 0,
                "min_power_w": None,
            },
            {
                "index": 2,
                "role": "peak",
                "name": "peak_power",
                "power_limit_w": 291,
                "max_power_w": 291,
                "min_power_w": None,
            },
        ],
    }


def status_report():

    mmio = domain(
        "intel-rapl-mmio", 45, 90, 55
    )

    msr = domain(
        "intel-rapl", 175, 175, 55
    )

    ranges = detector["derive_control_ranges"](
        [mmio, msr], mmio
    )

    return {
        "capability_detected": True,
        "selected_domain": mmio,
        "domains": [mmio, msr],
        "control_ranges": ranges,
    }


def make_policy_report(
    status,
    bios="G615LM.340",
    **identity_overrides,
):

    identity = {
        **POLICY["match"],
        "architecture": "x86_64",
        "bios_version": bios,
        **identity_overrides,
    }

    function = policy_api["build_report"]

    with patch.dict(function.__globals__, {
        "machine_identity": lambda: identity,
        "load_detector_report": lambda: (status, None),
        "load_policy_database": lambda: copy.deepcopy(DB),
    }):
        return function()


def make_ui(status, policy_report):

    # Exercise the actual Settings methods without Qt,
    # launching Settings, or contacting the real machine.

    tree = ast.parse((
        LIB / "settings/main.py"
    ).read_text())

    names = {
        "_processorPowerSessionControlObject",
        "_processorEffectiveRange",
        "_processorEffectiveRanges",
        "processorPowerControls",
    }

    methods = []

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.FunctionDef)
            and node.name in names
        ):
            node = copy.deepcopy(node)
            node.decorator_list = []
            methods.append(node)

    assert len(methods) == len(names)

    klass = ast.ClassDef(
        name="SettingsFixture",
        bases=[],
        keywords=[],
        body=methods,
        decorator_list=[],
    )

    module = ast.fix_missing_locations(
        ast.Module(body=[klass], type_ignores=[])
    )

    namespace = {"math": math}

    exec(
        compile(module, "<settings-fixture>", "exec"),
        namespace,
    )

    ui = namespace["SettingsFixture"]()

    ui._processorPowerObject = lambda: status
    ui._processorPowerPolicyObject = lambda: policy_report

    return ui


class ROGBeta2Tests(unittest.TestCase):

    def setUp(self):
        self.status = status_report()
        self.policy = make_policy_report(self.status)
        self.custom = POLICY["session_control"]["custom"]

    def test_current_values_belong_to_mmio(self):
        ranges = self.status["control_ranges"]
        self.assertEqual(
            ranges["pl1_w"]["current_w"], 45
        )
        self.assertEqual(
            ranges["pl2_w"]["current_w"], 90
        )

    def test_peer_maximum_is_not_current_value(self):
        for role in ("pl1_w", "pl2_w"):
            item = self.status["control_ranges"][role]

            self.assertEqual(item["max_w"], 175)
            self.assertEqual(
                item["max_source"], "peer-role-limit"
            )
            self.assertEqual(
                item["source_backend"], "intel-rapl"
            )

    def test_firmware_340_experimental_only(self):
        self.assertTrue(
            self.policy["firmware_validated"]
        )
        self.assertEqual(
            self.policy["policy_status"], "experimental"
        )
        self.assertEqual(
            self.policy["effective_permissions"],
            dict(
                controls=False,
                presets=False,
                persistence=False,
            ),
        )

    def test_firmware_338_retained(self):
        report = make_policy_report(
            self.status, "G615LM.338"
        )
        self.assertTrue(report["firmware_validated"])

    def test_unknown_firmware_locked(self):
        report = make_policy_report(
            self.status, "G615LM.999"
        )
        self.assertFalse(report["firmware_validated"])

        ui = make_ui(self.status, report)

        self.assertIsNone(
            ui._processorEffectiveRanges()
        )
        self.assertEqual(
            ui.processorPowerControls(), "Locked"
        )

    def test_other_hardware_locked(self):
        report = make_policy_report(
            self.status,
            product_name="Dell Latitude 5420",
            sys_vendor="Dell Inc.",
        )

        self.assertFalse(report["policy_match"])

        ui = make_ui(self.status, report)

        self.assertIsNone(
            ui._processorEffectiveRanges()
        )

    def test_writer_detected_ceiling(self):
        ranges = self.status["control_ranges"]

        self.assertEqual(
            writer["effective_range"](
                self.custom["pl1_w"],
                ranges["pl1_w"],
            ),
            (5, 175, 1),
        )

        self.assertEqual(
            writer["effective_range"](
                self.custom["pl2_w"],
                ranges["pl2_w"],
            ),
            (5, 175, 1),
        )

    def test_ui_session_control_available(self):
        ui = make_ui(self.status, self.policy)

        self.assertEqual(
            ui._processorEffectiveRanges(),
            ((5, 175, 1), (5, 175, 1)),
        )

        self.assertEqual(
            ui.processorPowerControls(),
            "Session only",
        )

    def test_inconsistent_msr_current_rejected(self):
        self.status["control_ranges"]["pl1_w"][
            "current_w"
        ] = 175

        ui = make_ui(self.status, self.policy)

        self.assertIsNone(
            ui._processorEffectiveRanges()
        )

        self.assertEqual(
            ui.processorPowerControls(), "Locked"
        )

    def test_missing_selected_constraint_rejected(self):
        self.status["selected_domain"][
            "constraints"
        ] = []

        ui = make_ui(self.status, self.policy)

        self.assertIsNone(
            ui._processorEffectiveRanges()
        )

    def test_backend_mismatch_rejected(self):
        self.status["selected_domain"][
            "backend_id"
        ] = "intel-rapl"

        ui = make_ui(self.status, self.policy)

        self.assertIsNone(
            ui._processorEffectiveRanges()
        )

    def test_persistence_disabled(self):
        self.assertFalse(
            POLICY["session_control"]["persistence"]
        )
        self.assertFalse(
            POLICY["permissions"]["persistence"]
        )

    def test_recommended_unchanged(self):
        self.assertEqual(
            POLICY["session_control"]["recommended"],
            {"pl1_w": 45, "pl2_w": 90},
        )


if __name__ == "__main__":
    unittest.main()
