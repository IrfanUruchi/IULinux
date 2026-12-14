#!/usr/bin/env bash

set +e
set +o pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-processor-power-policy"
DB="$ROOT/overlay/usr/share/iulinux/processor-power/policies.json"

TMP="$(mktemp -d)"

cleanup() {
    rm -rf "$TMP"
}

trap cleanup EXIT

DMI="$TMP/dmi"
CPUINFO="$TMP/cpuinfo"
REPORT="$TMP/report.json"
STATUS="$TMP/status-helper"

mkdir -p "$DMI"

cat >"$STATUS" <<'EOF'
#!/usr/bin/env bash
cat "$IULINUX_TEST_PROCESSOR_REPORT"
EOF

chmod 0755 "$STATUS"


write_rog_identity() {
    printf '%s\n' \
        'ASUSTeK COMPUTER INC.' \
        >"$DMI/sys_vendor"

    printf '%s\n' \
        'ROG Strix G16 G615LM_G615LM' \
        >"$DMI/product_name"

    printf '%s\n' \
        '1.0' \
        >"$DMI/product_version"

    printf '%s\n' \
        'ASUSTeK COMPUTER INC.' \
        >"$DMI/board_vendor"

    printf '%s\n' \
        'G615LM' \
        >"$DMI/board_name"

    printf '%s\n' \
        'G615LM.338' \
        >"$DMI/bios_version"

    cat >"$CPUINFO" <<'EOF'
processor   : 0
model name  : Intel(R) Core(TM) Ultra 9 275HX
EOF
}


write_latitude_identity() {
    printf '%s\n' \
        'Dell Inc.' \
        >"$DMI/sys_vendor"

    printf '%s\n' \
        'Latitude 5420' \
        >"$DMI/product_name"

    printf '%s\n' \
        'A00' \
        >"$DMI/product_version"

    printf '%s\n' \
        'Dell Inc.' \
        >"$DMI/board_vendor"

    printf '%s\n' \
        '0A20' \
        >"$DMI/board_name"

    printf '%s\n' \
        '1.54.1' \
        >"$DMI/bios_version"

    cat >"$CPUINFO" <<'EOF'
processor   : 0
model name  : 11th Gen Intel(R) Core(TM) i5-1145G7 @ 2.60GHz
EOF
}


write_detected_mmio() {
    cat >"$REPORT" <<'JSON'
{
  "capability_detected": true,
  "selected_domain": {
    "backend_id": "intel-rapl-mmio",
    "backend_name": "Intel RAPL MMIO",
    "name": "package-0",
    "semantics": "intel-rapl"
  }
}
JSON
}


run_policy() {
    IULINUX_DMI_ROOT="$DMI" \
    IULINUX_CPUINFO="$CPUINFO" \
    IULINUX_PROCESSOR_POWER_STATUS="$STATUS" \
    IULINUX_PROCESSOR_POWER_POLICY_DB="$DB" \
    IULINUX_TEST_PROCESSOR_REPORT="$REPORT" \
        "$HELPER"
}


echo '--- exact ROG experimental match ---'

write_rog_identity
write_detected_mmio

run_policy |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert data["read_only"] is True
assert data["capability_detected"] is True
assert data["policy_match"] is True

assert (
    data["policy_id"]
    == "asus-rog-g615lm-ultra9-275hx-intel-rapl-mmio"
)

assert data["policy_status"] == "experimental"
assert data["firmware_validated"] is True

assert data["effective_permissions"] == {
    "controls": False,
    "presets": False,
    "persistence": False,
}

assert (
    data["machine"]["bios_version"]
    == "G615LM.338"
)

print(
    "[PASS] exact ROG hardware + firmware "
    "matches experimental policy"
)
'

rog_rc=${PIPESTATUS[1]}


echo '--- same ROG, unknown firmware ---'

printf '%s\n' \
    'G615LM.999' \
    >"$DMI/bios_version"

run_policy |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert data["policy_match"] is True
assert data["policy_status"] == "firmware-unverified"
assert data["firmware_validated"] is False

assert data["effective_permissions"] == {
    "controls": False,
    "presets": False,
    "persistence": False,
}

print(
    "[PASS] untested firmware fails closed"
)
'

firmware_rc=${PIPESTATUS[1]}


echo '--- Dell Latitude must not inherit ROG policy ---'

write_latitude_identity
write_detected_mmio

run_policy |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert data["capability_detected"] is True
assert data["policy_match"] is False
assert data["policy_id"] is None
assert data["policy_status"] == "unvalidated"

assert data["effective_permissions"] == {
    "controls": False,
    "presets": False,
    "persistence": False,
}

print(
    "[PASS] Latitude does not inherit ROG policy"
)
'

latitude_rc=${PIPESTATUS[1]}


echo '--- CPU mismatch must fail exact machine policy ---'

write_rog_identity

cat >"$CPUINFO" <<'EOF'
processor   : 0
model name  : Intel(R) Core(TM) Ultra 7 0000
EOF

run_policy |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert data["policy_match"] is False
assert data["policy_status"] == "unvalidated"

print(
    "[PASS] CPU mismatch fails exact policy"
)
'

cpu_rc=${PIPESTATUS[1]}


echo '--- no processor capability ---'

write_rog_identity

cat >"$REPORT" <<'JSON'
{
  "capability_detected": false,
  "selected_domain": null
}
JSON

run_policy |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert data["capability_detected"] is False
assert data["policy_match"] is False
assert data["policy_status"] == "no-capability"

assert data["effective_permissions"] == {
    "controls": False,
    "presets": False,
    "persistence": False,
}

print(
    "[PASS] no capability fails closed"
)
'

capability_rc=${PIPESTATUS[1]}


echo
echo '=== TEST RESULT ==='

printf \
'rog=%s firmware=%s latitude=%s cpu=%s capability=%s\n' \
    "$rog_rc" \
    "$firmware_rc" \
    "$latitude_rc" \
    "$cpu_rc" \
    "$capability_rc"

if [[ "$rog_rc" -ne 0 ]] ||
   [[ "$firmware_rc" -ne 0 ]] ||
   [[ "$latitude_rc" -ne 0 ]] ||
   [[ "$cpu_rc" -ne 0 ]] ||
   [[ "$capability_rc" -ne 0 ]]; then
    exit 1
fi

echo '[PASS] IULinux processor power validation policy'
