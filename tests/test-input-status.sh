#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-input-status"

TMP="$(mktemp -d)"

trap \
    'rm -rf "$TMP"' \
    EXIT

INPUT="$TMP/input"

mkdir -p \
    "$INPUT/event0/device" \
    "$INPUT/event1/device" \
    "$INPUT/event2/device" \
    "$INPUT/event3/device" \
    "$INPUT/event4/device"

printf '%s\n' \
    'AT Translated Set 2 keyboard' \
    >"$INPUT/event0/device/name"

printf '%s\n' \
    'Test USB Mouse' \
    >"$INPUT/event1/device/name"

printf '%s\n' \
    'I2C Precision Touchpad' \
    >"$INPUT/event2/device/name"

printf '%s\n' \
    'Touchscreen Controller' \
    >"$INPUT/event3/device/name"

printf '%s\n' \
    'Drawing Tablet Pen' \
    >"$INPUT/event4/device/name"

cat >"$TMP/keyboard" <<'EOF'
XKBMODEL="pc105"
XKBLAYOUT="us"
XKBVARIANT=""
XKBOPTIONS=""
EOF


echo '--- complete input stack ---'

IULINUX_INPUT_ROOT="$INPUT" \
IULINUX_KEYBOARD_CONFIG="$TMP/keyboard" \
"$HELPER" \
    >"$TMP/input.json"

python3 - "$TMP/input.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["provider"] == "Linux input"

assert data["device_count"] == 5

assert data["keyboard_count"] == 1
assert data["mouse_count"] == 1
assert data["touchpad_count"] == 1
assert data["touchscreen_count"] == 1
assert data["tablet_count"] == 1

assert (
    data["keyboard"]["layout"]
    == "us"
)

assert (
    data["keyboard"]["model"]
    == "pc105"
)

types = {
    item["type"]
    for item in data["devices"]
}

assert {
    "keyboard",
    "mouse",
    "touchpad",
    "touchscreen",
    "tablet",
}.issubset(
    types
)

print(
    "[PASS] input devices classified"
)

print(
    "[PASS] keyboard layout parsed"
)

print(
    "[PASS] pointer/touch devices counted"
)
PY

complete_rc=$?


echo
echo '--- missing sysfs/config must fail soft ---'

IULINUX_INPUT_ROOT="$TMP/missing-input" \
IULINUX_KEYBOARD_CONFIG="$TMP/missing-keyboard" \
"$HELPER" \
    >"$TMP/missing.json"

python3 - "$TMP/missing.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["device_count"] == 0
assert data["keyboard_count"] == 0
assert data["mouse_count"] == 0
assert data["touchpad_count"] == 0

assert (
    data["keyboard"]["layout"]
    == ""
)

print(
    "[PASS] missing hardware/config fails soft"
)
PY

missing_rc=$?


echo
echo '=== INPUT TEST RESULT ==='

printf \
'complete=%s missing=%s\n' \
    "$complete_rc" \
    "$missing_rc"

if [[ "$complete_rc" -eq 0 ]] &&
   [[ "$missing_rc" -eq 0 ]]; then

    echo '[PASS] IULinux input detector'
    exit 0
fi

exit 1
