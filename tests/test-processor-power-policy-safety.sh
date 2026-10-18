#!/usr/bin/env bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.."
    pwd
)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-processor-power-policy"
BASE_DB="$ROOT/overlay/usr/share/iulinux/processor-power/policies.json"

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


run_policy() {
    local database="$1"

    IULINUX_DMI_ROOT="$DMI" \
    IULINUX_CPUINFO="$CPUINFO" \
    IULINUX_PROCESSOR_POWER_STATUS="$STATUS" \
    IULINUX_PROCESSOR_POWER_POLICY_DB="$database" \
    IULINUX_TEST_PROCESSOR_REPORT="$REPORT" \
        "$HELPER"
}


echo '--- validated policy with NO tested BIOS list ---'

NO_BIOS_DB="$TMP/no-bios.json"

python3 - \
    "$BASE_DB" \
    "$NO_BIOS_DB" <<'PY'
import copy
import json
import sys

source, target = sys.argv[1:3]

with open(
    source,
    encoding="utf-8",
) as handle:
    data = json.load(handle)

policy = data["policies"][0]

policy["status"] = "validated"
policy["tested_bios_versions"] = []

policy["permissions"] = {
    "controls": True,
    "presets": True,
    "persistence": True,
}

with open(
    target,
    "w",
    encoding="utf-8",
) as handle:
    json.dump(
        data,
        handle,
        indent=2,
    )
PY

run_policy "$NO_BIOS_DB" |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert data["policy_match"] is True
assert data["firmware_validated"] is False

assert (
    data["policy_status"]
    == "firmware-unverified"
)

assert data["effective_permissions"] == {
    "controls": False,
    "presets": False,
    "persistence": False,
}

print(
    "[PASS] missing BIOS validation list "
    "cannot authorize controls"
)
'

bios_empty_rc=${PIPESTATUS[1]}


echo '--- duplicate exact hardware policies ---'

DUPLICATE_DB="$TMP/duplicate.json"

python3 - \
    "$BASE_DB" \
    "$DUPLICATE_DB" <<'PY'
import copy
import json
import sys

source, target = sys.argv[1:3]

with open(
    source,
    encoding="utf-8",
) as handle:
    data = json.load(handle)

first = data["policies"][0]

first["status"] = "validated"
first["permissions"] = {
    "controls": True,
    "presets": True,
    "persistence": True,
}

duplicate = copy.deepcopy(
    first
)

duplicate["id"] = (
    first["id"]
    + "-duplicate"
)

data["policies"].append(
    duplicate
)

with open(
    target,
    "w",
    encoding="utf-8",
) as handle:
    json.dump(
        data,
        handle,
        indent=2,
    )
PY

run_policy "$DUPLICATE_DB" |
python3 -c '
import json
import sys

data = json.load(sys.stdin)

assert data["capability_detected"] is True
assert data["policy_match"] is False

assert (
    data["policy_status"]
    == "ambiguous-policy"
)

assert data["policy_id"] is None
assert data["firmware_validated"] is False

assert data["effective_permissions"] == {
    "controls": False,
    "presets": False,
    "persistence": False,
}

assert any(
    "Multiple IULinux processor-power policies"
    in note
    for note in data["notes"]
)

print(
    "[PASS] duplicate policy matches "
    "fail closed"
)
'

duplicate_rc=${PIPESTATUS[1]}


echo
echo '=== SAFETY TEST RESULT ==='

printf \
    'empty-bios=%s duplicate=%s\n' \
    "$bios_empty_rc" \
    "$duplicate_rc"

if [[ "$bios_empty_rc" -ne 0 ]] ||
   [[ "$duplicate_rc" -ne 0 ]]; then
    exit 1
fi

echo '[PASS] Processor power policy fail-closed safety'
