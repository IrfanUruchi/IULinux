#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-processor-power-status"

TMP="$(mktemp -d)"

trap \
    'rm -rf "$TMP"' \
    EXIT


write_domain()
{
    local domain="$1"
    local pl1="$2"
    local pl1max="$3"
    local pl2="$4"
    local pl2max="$5"
    local peak="$6"

    mkdir -p "$domain"

    printf '%s\n' \
        'package-0' \
        >"$domain/name"

    printf '%s\n' \
        '1' \
        >"$domain/enabled"

    printf '%s\n' \
        'long_term' \
        >"$domain/constraint_0_name"

    printf '%s\n' \
        "$pl1" \
        >"$domain/constraint_0_power_limit_uw"

    printf '%s\n' \
        "$pl1max" \
        >"$domain/constraint_0_max_power_uw"

    printf '%s\n' \
        'short_term' \
        >"$domain/constraint_1_name"

    printf '%s\n' \
        "$pl2" \
        >"$domain/constraint_1_power_limit_uw"

    printf '%s\n' \
        "$pl2max" \
        >"$domain/constraint_1_max_power_uw"

    printf '%s\n' \
        'peak_power' \
        >"$domain/constraint_2_name"

    printf '%s\n' \
        "$peak" \
        >"$domain/constraint_2_power_limit_uw"

    printf '%s\n' \
        '0' \
        >"$domain/constraint_2_max_power_uw"
}


echo '--- ROG-like normal role resolution ---'

ROG="$TMP/rog"

write_domain \
    "$ROG/intel-rapl-mmio:0" \
    135000000 \
    55000000 \
    160000000 \
    0 \
    291000000

write_domain \
    "$ROG/intel-rapl:0" \
    175000000 \
    55000000 \
    175000000 \
    0 \
    291000000

IULINUX_POWERCAP_ROOT="$ROG" \
IULINUX_ASUS_ARMOURY_ROOT="$TMP/no-armoury-rog" \
"$HELPER" \
    >"$TMP/rog-normal.json"

python3 - "$TMP/rog-normal.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

ranges = data["control_ranges"]

assert ranges["pl1_w"]["current_w"] == 135.0
assert ranges["pl2_w"]["current_w"] == 160.0

assert ranges["pl1_w"]["max_w"] == 175.0
assert ranges["pl2_w"]["max_w"] == 175.0

assert ranges["pl1_w"]["max_source"] == "peer-role-limit"
assert ranges["pl2_w"]["max_source"] == "peer-role-limit"

assert ranges["pl1_w"]["max_w"] != 291.0
assert ranges["pl2_w"]["max_w"] != 291.0

print("[PASS] ROG normal PL1 ceiling = 175 W")
print("[PASS] ROG normal PL2 ceiling = 175 W")
print("[PASS] ROG 291 W peak is informational only")
PY

rog_rc=$?


echo
echo '--- ROG-like lowered-current stability regression ---'

printf '%s\n' \
    '5000000' \
    >"$ROG/intel-rapl-mmio:0/constraint_0_power_limit_uw"

printf '%s\n' \
    '5000000' \
    >"$ROG/intel-rapl-mmio:0/constraint_1_power_limit_uw"

IULINUX_POWERCAP_ROOT="$ROG" \
IULINUX_ASUS_ARMOURY_ROOT="$TMP/no-armoury-rog" \
"$HELPER" \
    >"$TMP/rog-low.json"

python3 - "$TMP/rog-low.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

ranges = data["control_ranges"]

assert ranges["pl1_w"]["current_w"] == 5.0
assert ranges["pl2_w"]["current_w"] == 5.0

assert ranges["pl1_w"]["max_w"] == 175.0
assert ranges["pl2_w"]["max_w"] == 175.0

assert ranges["pl1_w"]["max_source"] == "peer-role-limit"
assert ranges["pl2_w"]["max_source"] == "peer-role-limit"

assert ranges["pl1_w"]["max_w"] != 55.0
assert ranges["pl1_w"]["max_w"] != 291.0

print("[PASS] ROG lowered PL1 still resolves to 175 W")
print("[PASS] ROG lowered PL2 still resolves to 175 W")
print("[PASS] lowering current cannot resurrect bogus 55 W max")
print("[PASS] 291 W peak remains excluded")
PY

rog_low_rc=$?


echo
echo '--- Dell-like role resolution ---'

DELL="$TMP/dell"

write_domain \
    "$DELL/intel-rapl-mmio:0" \
    15000000 \
    28000000 \
    18750000 \
    0 \
    105000000

write_domain \
    "$DELL/intel-rapl:0" \
    200000000 \
    28000000 \
    60000000 \
    0 \
    105000000

IULINUX_POWERCAP_ROOT="$DELL" \
IULINUX_ASUS_ARMOURY_ROOT="$TMP/no-armoury-dell" \
"$HELPER" \
    >"$TMP/dell.json"

python3 - "$TMP/dell.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

ranges = data["control_ranges"]

assert ranges["pl1_w"]["current_w"] == 15.0
assert ranges["pl2_w"]["current_w"] == 18.75

assert ranges["pl1_w"]["max_w"] == 28.0
assert ranges["pl2_w"]["max_w"] == 60.0

assert (
    ranges["pl1_w"]["max_source"]
    == "selected-explicit-max"
)

assert (
    ranges["pl2_w"]["max_source"]
    == "peer-role-limit"
)

assert ranges["pl1_w"]["max_w"] != 105.0
assert ranges["pl2_w"]["max_w"] != 105.0

print("[PASS] Dell PL1 ceiling = 28 W")
print("[PASS] Dell PL2 ceiling = 60 W")
print("[PASS] Dell 105 W peak is informational only")
PY

dell_rc=$?


echo
echo '=== RANGE TEST RESULT ==='

printf \
'rog=%s rog-low=%s dell=%s\n' \
    "$rog_rc" \
    "$rog_low_rc" \
    "$dell_rc"

if [[ "$rog_rc" -eq 0 ]] &&
   [[ "$rog_low_rc" -eq 0 ]] &&
   [[ "$dell_rc" -eq 0 ]]; then

    echo '[PASS] stable role-specific PL1 / PL2 range resolver'
    exit 0
fi

exit 1
