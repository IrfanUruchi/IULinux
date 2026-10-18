#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd
)"

CONTROL="$ROOT/overlay/usr/lib/iulinux/iulinux-processor-power-control"

TMP="$(
    mktemp -d
)"

trap \
    'rm -rf "$TMP"' \
    EXIT

DOMAIN="$TMP/powercap/intel-rapl-mmio:0"

mkdir -p "$DOMAIN"

printf '%s\n' \
    '135000000' \
    >"$DOMAIN/constraint_0_power_limit_uw"

printf '%s\n' \
    '160000000' \
    >"$DOMAIN/constraint_1_power_limit_uw"

STATUS_JSON="$TMP/status.json"
POLICY_JSON="$TMP/policy.json"

STATUS_HELPER="$TMP/status-helper"
POLICY_HELPER="$TMP/policy-helper"

cat >"$STATUS_JSON" <<EOF
{
  "schema_version": 1,
  "read_only": true,
  "capability_detected": true,
  "control_ranges": {
    "pl1_w": {
      "role": "sustained",
      "current_w": 135.0,
      "min_w": null,
      "max_w": 175.0,
      "max_source": "peer-role-limit"
    },
    "pl2_w": {
      "role": "short-term",
      "current_w": 175.0,
      "min_w": null,
      "max_w": 175.0,
      "max_source": "peer-role-limit"
    }
  },
  "selected_domain": {
    "path": "$DOMAIN",
    "name": "package-0",
    "backend_id": "intel-rapl-mmio",
    "backend_name": "Intel RAPL MMIO",
    "semantics": "intel-rapl",
    "constraints": [
      {
        "index": 0,
        "role": "sustained"
      },
      {
        "index": 1,
        "role": "short-term"
      }
    ]
  }
}
EOF

cat >"$POLICY_JSON" <<'EOF'
{
  "schema_version": 1,
  "read_only": true,
  "capability_detected": true,
  "policy_match": true,
  "policy_id": "test-rog",
  "policy_status": "experimental",
  "firmware_validated": true,
  "backend": {
    "backend_id": "intel-rapl-mmio",
    "backend_name": "Intel RAPL MMIO",
    "domain_name": "package-0",
    "semantics": "intel-rapl"
  },
  "policy": {
    "id": "test-rog",
    "status": "experimental",
    "session_control": {
      "development_enabled": true,
      "persistence": false,
      "recommended": {
        "pl1_w": 45,
        "pl2_w": 90
      },
      "custom": {
        "pl1_w": {
          "min": 5,
          "step": 1,
          "max_source": "detected-role"
        },
        "pl2_w": {
          "min": 5,
          "step": 1,
          "max_source": "detected-role"
        }
      }
    }
  }
}
EOF

cat >"$STATUS_HELPER" <<EOF
#!/bin/sh
cat "$STATUS_JSON"
EOF

cat >"$POLICY_HELPER" <<EOF
#!/bin/sh
cat "$POLICY_JSON"
EOF

chmod 0755 \
    "$STATUS_HELPER" \
    "$POLICY_HELPER"

common_env=(
    "IULINUX_PROCESSOR_POWER_TESTING=1"
    "IULINUX_PROCESSOR_POWER_TEST_ROOT=$TMP"
    "IULINUX_PROCESSOR_POWER_STATUS=$STATUS_HELPER"
    "IULINUX_PROCESSOR_POWER_POLICY=$POLICY_HELPER"
    "IULINUX_PROCESSOR_POWER_LOCK=$TMP/control.lock"
)

echo '--- apply recommended ---'

env \
    "${common_env[@]}" \
    "$CONTROL" \
    apply-recommended \
    >"$TMP/result.json"

apply_rc=$?

python3 - "$TMP/result.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["status"] == "ok"
assert data["session_only"] is True
assert data["after"]["pl1_w"] == 45.0
assert data["after"]["pl2_w"] == 90.0
PY

result_rc=$?

pl1="$(
    cat "$DOMAIN/constraint_0_power_limit_uw"
)"

pl2="$(
    cat "$DOMAIN/constraint_1_power_limit_uw"
)"

if [[ "$pl1" == "45000000" ]] &&
   [[ "$pl2" == "90000000" ]]; then
    values_rc=0
    echo '[PASS] Recommended limits written and verified'
else
    values_rc=1
    echo "[FAIL] Unexpected values: PL1=$pl1 PL2=$pl2"
fi

echo
echo '--- apply custom ---'

env \
    "${common_env[@]}" \
    "$CONTROL" \
    apply-custom \
    175 \
    175 \
    >"$TMP/custom.json"

custom_command_rc=$?

python3 - "$TMP/custom.json" <<'PY2'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["status"] == "ok"
assert data["mode"] == "custom"
assert data["session_only"] is True
assert data["after"]["pl1_w"] == 175.0
assert data["after"]["pl2_w"] == 175.0
PY2

custom_result_rc=$?

pl1="$(
    cat "$DOMAIN/constraint_0_power_limit_uw"
)"

pl2="$(
    cat "$DOMAIN/constraint_1_power_limit_uw"
)"

if [[ "$custom_command_rc" -eq 0 ]] &&
   [[ "$custom_result_rc" -eq 0 ]] &&
   [[ "$pl1" == "175000000" ]] &&
   [[ "$pl2" == "175000000" ]]; then
    custom_values_rc=0
    echo '[PASS] Dynamic PL1/PL2 endpoint 175 W / 175 W written and verified'
else
    custom_values_rc=1
    echo \
        "[FAIL] custom: command=$custom_command_rc result=$custom_result_rc PL1=$pl1 PL2=$pl2"
fi

echo
echo '--- apply minimum custom ---'

env \
    "${common_env[@]}" \
    "$CONTROL" \
    apply-custom \
    5 \
    5 \
    >"$TMP/minimum.json"

low_command_rc=$?

python3 - "$TMP/minimum.json" <<'PY2'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["status"] == "ok"
assert data["mode"] == "custom"
assert data["session_only"] is True
assert data["after"]["pl1_w"] == 5.0
assert data["after"]["pl2_w"] == 5.0
PY2

low_result_rc=$?

pl1="$(
    cat "$DOMAIN/constraint_0_power_limit_uw"
)"

pl2="$(
    cat "$DOMAIN/constraint_1_power_limit_uw"
)"

if [[ "$low_command_rc" -eq 0 ]] &&
   [[ "$low_result_rc" -eq 0 ]] &&
   [[ "$pl1" == "5000000" ]] &&
   [[ "$pl2" == "5000000" ]]; then
    low_values_rc=0
    echo '[PASS] Minimum PL1/PL2 5 W / 5 W written and verified'
else
    low_values_rc=1
    echo \
        "[FAIL] minimum: command=$low_command_rc result=$low_result_rc PL1=$pl1 PL2=$pl2"
fi

echo
echo '--- restore high endpoint for range tests ---'

env \
    "${common_env[@]}" \
    "$CONTROL" \
    apply-custom \
    175 \
    175 \
    >"$TMP/minimum-restore.json" \
    2>&1

low_restore_command_rc=$?

pl1="$(
    cat "$DOMAIN/constraint_0_power_limit_uw"
)"

pl2="$(
    cat "$DOMAIN/constraint_1_power_limit_uw"
)"

if [[ "$low_restore_command_rc" -eq 0 ]] &&
   [[ "$pl1" == "175000000" ]] &&
   [[ "$pl2" == "175000000" ]]; then
    low_restore_rc=0
    echo '[PASS] High endpoint restored after minimum test'
else
    low_restore_rc=1
    echo \
        "[FAIL] minimum restore: command=$low_restore_command_rc PL1=$pl1 PL2=$pl2"
fi

echo
echo '--- out-of-range custom value must fail closed ---'

env \
    "${common_env[@]}" \
    "$CONTROL" \
    apply-custom \
    180 \
    175 \
    >"$TMP/range.out" \
    2>&1

range_command_rc=$?

pl1="$(
    cat "$DOMAIN/constraint_0_power_limit_uw"
)"

pl2="$(
    cat "$DOMAIN/constraint_1_power_limit_uw"
)"

if [[ "$range_command_rc" -ne 0 ]] &&
   [[ "$pl1" == "175000000" ]] &&
   [[ "$pl2" == "175000000" ]]; then
    range_rc=0
    echo '[PASS] Out-of-policy power request rejected without writes'
else
    range_rc=1
    echo \
        "[FAIL] range: command=$range_command_rc PL1=$pl1 PL2=$pl2"
fi

echo
echo '--- PL2 above policy maximum must fail closed ---'

env \
    "${common_env[@]}" \
    "$CONTROL" \
    apply-custom \
    175 \
    180 \
    >"$TMP/pl2-range.out" \
    2>&1

pl2_range_command_rc=$?

pl1="$(
    cat "$DOMAIN/constraint_0_power_limit_uw"
)"

pl2="$(
    cat "$DOMAIN/constraint_1_power_limit_uw"
)"

if [[ "$pl2_range_command_rc" -ne 0 ]] &&
   [[ "$pl1" == "175000000" ]] &&
   [[ "$pl2" == "175000000" ]]; then
    pl2_range_rc=0
    echo '[PASS] PL2 above policy maximum rejected without writes'
else
    pl2_range_rc=1
    echo \
        "[FAIL] PL2 range: command=$pl2_range_command_rc PL1=$pl1 PL2=$pl2"
fi

echo
echo '--- injected partial failure must rollback ---'

printf '%s\n' \
    '135000000' \
    >"$DOMAIN/constraint_0_power_limit_uw"

printf '%s\n' \
    '160000000' \
    >"$DOMAIN/constraint_1_power_limit_uw"

env \
    "${common_env[@]}" \
    "IULINUX_PROCESSOR_POWER_TEST_FAIL_AFTER_FIRST_WRITE=1" \
    "$CONTROL" \
    apply-recommended \
    >"$TMP/failure.out" \
    2>&1

failure_command_rc=$?

pl1="$(
    cat "$DOMAIN/constraint_0_power_limit_uw"
)"

pl2="$(
    cat "$DOMAIN/constraint_1_power_limit_uw"
)"

if [[ "$failure_command_rc" -ne 0 ]] &&
   [[ "$pl1" == "135000000" ]] &&
   [[ "$pl2" == "160000000" ]]; then
    rollback_rc=0
    echo '[PASS] Partial write failure rolled back both limits'
else
    rollback_rc=1
    echo \
        "[FAIL] rollback: command=$failure_command_rc PL1=$pl1 PL2=$pl2"
fi

echo
echo '--- unmatched hardware policy must fail closed ---'

python3 - "$POLICY_JSON" <<'PY'
import json
import sys

path = sys.argv[1]

with open(
    path,
    encoding="utf-8",
) as handle:
    data = json.load(handle)

data["policy_match"] = False
data["policy"] = None
data["policy_id"] = None
data["policy_status"] = "unvalidated"
data["firmware_validated"] = False

with open(
    path,
    "w",
    encoding="utf-8",
) as handle:
    json.dump(
        data,
        handle,
        indent=2,
    )
PY

printf '%s\n' \
    '135000000' \
    >"$DOMAIN/constraint_0_power_limit_uw"

printf '%s\n' \
    '160000000' \
    >"$DOMAIN/constraint_1_power_limit_uw"

env \
    "${common_env[@]}" \
    "$CONTROL" \
    apply-recommended \
    >"$TMP/unmatched.out" \
    2>&1

unmatched_command_rc=$?

pl1="$(
    cat "$DOMAIN/constraint_0_power_limit_uw"
)"

pl2="$(
    cat "$DOMAIN/constraint_1_power_limit_uw"
)"

if [[ "$unmatched_command_rc" -ne 0 ]] &&
   [[ "$pl1" == "135000000" ]] &&
   [[ "$pl2" == "160000000" ]]; then
    unmatched_rc=0
    echo '[PASS] Unmatched hardware cannot write processor limits'
else
    unmatched_rc=1
    echo \
        "[FAIL] unmatched: command=$unmatched_command_rc PL1=$pl1 PL2=$pl2"
fi

echo
echo '=== CONTROL TEST RESULT ==='

printf \
'apply=%s result=%s values=%s custom=%s custom-result=%s custom-values=%s low=%s low-result=%s low-values=%s low-restore=%s range=%s pl2-range=%s rollback=%s unmatched=%s\n' \
    "$apply_rc" \
    "$result_rc" \
    "$values_rc" \
    "$custom_command_rc" \
    "$custom_result_rc" \
    "$custom_values_rc" \
    "$low_command_rc" \
    "$low_result_rc" \
    "$low_values_rc" \
    "$low_restore_rc" \
    "$range_rc" \
    "$pl2_range_rc" \
    "$rollback_rc" \
    "$unmatched_rc"

if [[ "$apply_rc" -eq 0 ]] &&
   [[ "$result_rc" -eq 0 ]] &&
   [[ "$values_rc" -eq 0 ]] &&
   [[ "$custom_command_rc" -eq 0 ]] &&
   [[ "$custom_result_rc" -eq 0 ]] &&
   [[ "$custom_values_rc" -eq 0 ]] &&
   [[ "$low_command_rc" -eq 0 ]] &&
   [[ "$low_result_rc" -eq 0 ]] &&
   [[ "$low_values_rc" -eq 0 ]] &&
   [[ "$low_restore_rc" -eq 0 ]] &&
   [[ "$range_rc" -eq 0 ]] &&
   [[ "$pl2_range_rc" -eq 0 ]] &&
   [[ "$rollback_rc" -eq 0 ]] &&
   [[ "$unmatched_rc" -eq 0 ]]; then
    echo '[PASS] IULinux transactional processor power control'
    exit 0
fi

exit 1
