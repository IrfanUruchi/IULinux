#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$PROJECT_ROOT/overlay/usr/lib/iulinux/iulinux-processor-power-status"

fail()
{
    echo "[FAIL] processor power detection: $*" >&2
    exit 1
}

TMP="$(
    mktemp -d
)"

trap 'rm -rf "$TMP"' EXIT

POWERCAP="$TMP/powercap"
ARMOURY="$TMP/armoury"

mkdir -p \
    "$POWERCAP/intel-rapl-mmio:7" \
    "$POWERCAP/intel-rapl:3" \
    "$ARMOURY/cpu_ppt_probe"

MMIO="$POWERCAP/intel-rapl-mmio:7"
MSR="$POWERCAP/intel-rapl:3"

printf '%s\n' \
    'package-0' \
    > "$MMIO/name"

printf '%s\n' \
    '1' \
    > "$MMIO/enabled"

printf '%s\n' \
    'long_term' \
    > "$MMIO/constraint_0_name"

printf '%s\n' \
    '45000000' \
    > "$MMIO/constraint_0_power_limit_uw"

printf '%s\n' \
    '5000000' \
    > "$MMIO/constraint_0_min_power_uw"

printf '%s\n' \
    '160000000' \
    > "$MMIO/constraint_0_max_power_uw"

printf '%s\n' \
    '28000000' \
    > "$MMIO/constraint_0_time_window_us"

printf '%s\n' \
    'short_term' \
    > "$MMIO/constraint_1_name"

printf '%s\n' \
    '90000000' \
    > "$MMIO/constraint_1_power_limit_uw"

printf '%s\n' \
    '200000000' \
    > "$MMIO/constraint_1_max_power_uw"

# Make one constraint genuinely read-only.
chmod 0444 \
    "$MMIO/constraint_1_power_limit_uw"

printf '%s\n' \
    'package-0' \
    > "$MSR/name"

printf '%s\n' \
    'long_term' \
    > "$MSR/constraint_0_name"

printf '%s\n' \
    '175000000' \
    > "$MSR/constraint_0_power_limit_uw"

printf '%s\n' \
    'short_term' \
    > "$MSR/constraint_1_name"

printf '%s\n' \
    '175000000' \
    > "$MSR/constraint_1_power_limit_uw"

printf '%s\n' \
    'No such device' \
    > "$ARMOURY/cpu_ppt_probe/current_value"

OUT="$TMP/report.json"

IULINUX_POWERCAP_ROOT="$POWERCAP" \
IULINUX_ASUS_ARMOURY_ROOT="$ARMOURY" \
"$HELPER" > "$OUT"

python3 - "$OUT" <<'PY'
import json
import sys

path = sys.argv[1]

with open(path) as handle:
    data = json.load(handle)

assert data["schema_version"] == 1
assert data["read_only"] is True
assert data["capability_detected"] is True

selected = data["selected_domain"]

# Dynamic index: this must work even though MMIO is :7,
# not an assumed :0.
assert selected["backend_id"] == "intel-rapl-mmio"
assert selected["name"] == "package-0"

constraints = {
    item["role"]: item
    for item in selected["constraints"]
}

assert constraints["sustained"]["power_limit_w"] == 45.0
assert constraints["short-term"]["power_limit_w"] == 90.0

backend_defined = [
    item
    for item in selected["constraints"]
    if item["role"] == "backend-defined"
]

# A backend-defined value must never masquerade as a validated PL1/PL2.
for item in backend_defined:
    assert "PL1" not in item["label"]
    assert "PL2" not in item["label"]

assert constraints["sustained"]["max_power_w"] == 160.0
assert constraints["short-term"]["max_power_w"] == 200.0

assert constraints["short-term"]["control"]["access"] == "read-only"

assert len(data["domains"]) == 2

armoury = data["vendor_backends"][0]

assert armoury["provider"] == "asus-armoury"
assert armoury["present"] is True
assert (
    armoury["candidate_attributes"][0]["current_value"]
    == "No such device"
)

print("[PASS] dynamic Intel RAPL MMIO detection")
print("[PASS] no hardcoded powercap index")
print("[PASS] MSR/MMIO remain distinct backends")
print("[PASS] sustained/short-term semantics came from names")
print("[PASS] read/write capability metadata")
print("[PASS] ASUS Armoury probe remains separate")
PY

EMPTY="$TMP/empty-powercap"

mkdir -p "$EMPTY"

IULINUX_POWERCAP_ROOT="$EMPTY" \
IULINUX_ASUS_ARMOURY_ROOT="$TMP/no-armoury" \
"$HELPER" |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert data["capability_detected"] is False
assert data["selected_domain"] is None
assert data["domains"] == []
assert data["read_only"] is True

print("[PASS] unsupported hardware fails closed")
'


# ------------------------------------------------------------
# Non-Intel / backend-defined semantics.
#
# This intentionally uses a non-zero constraint index and a
# backend name containing AMD. It must remain backend-defined;
# IULinux must not invent Intel PL1/PL2 terminology.
# ------------------------------------------------------------

AMD_POWERCAP="$TMP/amd-powercap"

mkdir -p \
    "$AMD_POWERCAP/amd-package:4"

AMD_DOMAIN="$AMD_POWERCAP/amd-package:4"

printf '%s\n' \
    'package-0' \
    > "$AMD_DOMAIN/name"

printf '%s\n' \
    '1' \
    > "$AMD_DOMAIN/enabled"

printf '%s\n' \
    'sustained' \
    > "$AMD_DOMAIN/constraint_3_name"

printf '%s\n' \
    '35000000' \
    > "$AMD_DOMAIN/constraint_3_power_limit_uw"

IULINUX_POWERCAP_ROOT="$AMD_POWERCAP" \
IULINUX_ASUS_ARMOURY_ROOT="$TMP/no-armoury-amd" \
"$HELPER" |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert data["capability_detected"] is True

selected = data["selected_domain"]

assert selected["backend_id"] == "amd-powercap"
assert selected["semantics"] == "backend-defined"

constraint = selected["constraints"][0]

assert constraint["index"] == 3
assert constraint["power_limit_w"] == 35.0
assert constraint["role"] == "backend-defined"
assert "PL1" not in constraint["label"]
assert "PL2" not in constraint["label"]

assert data["vendor_backends"] == []

print(
    "[PASS] non-Intel backend keeps "
    "backend-defined semantics"
)
'


# ------------------------------------------------------------
# Generic non-processor powercap domain.
#
# Detection may list it, but processor capability must fail
# closed instead of arbitrarily selecting an unrelated device.
# ------------------------------------------------------------

OTHER_POWERCAP="$TMP/other-powercap"

mkdir -p \
    "$OTHER_POWERCAP/platform-zone:9"

OTHER_DOMAIN="$OTHER_POWERCAP/platform-zone:9"

printf '%s\n' \
    'accelerator' \
    > "$OTHER_DOMAIN/name"

printf '%s\n' \
    '50000000' \
    > "$OTHER_DOMAIN/constraint_0_power_limit_uw"

IULINUX_POWERCAP_ROOT="$OTHER_POWERCAP" \
IULINUX_ASUS_ARMOURY_ROOT="$TMP/no-armoury-other" \
"$HELPER" |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert len(data["domains"]) == 1
assert data["selected_domain"] is None
assert data["capability_detected"] is False

print(
    "[PASS] unrelated powercap domain "
    "does not become processor control"
)
'

echo "[PASS] IULinux processor power read-only detector"
