#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-connectivity-status"

TMP="$(mktemp -d)"

trap \
    'rm -rf "$TMP"' \
    EXIT


cat >"$TMP/nmcli" <<'EOF'
#!/bin/sh

case "$*" in
    *"device status"*)
        cat <<'OUT'
wlan0:wifi:connected:IULinux Lab
eth0:ethernet:disconnected:
OUT
        ;;
    *"radio wifi"*)
        echo enabled
        ;;
    *)
        exit 1
        ;;
esac
EOF


cat >"$TMP/ip" <<'EOF'
#!/bin/sh

cat <<'JSON'
[
  {
    "ifname": "lo",
    "address": "00:00:00:00:00:00",
    "addr_info": [
      {
        "family": "inet",
        "local": "127.0.0.1",
        "prefixlen": 8
      }
    ]
  },
  {
    "ifname": "wlan0",
    "address": "02:11:22:33:44:55",
    "addr_info": [
      {
        "family": "inet",
        "local": "192.168.1.50",
        "prefixlen": 24
      },
      {
        "family": "inet6",
        "local": "fe80::1234",
        "prefixlen": 64
      }
    ]
  }
]
JSON
EOF


cat >"$TMP/rfkill" <<'EOF'
#!/bin/sh

cat <<'OUT'
0: hci0: Bluetooth
    Soft blocked: no
    Hard blocked: no
OUT
EOF


cat >"$TMP/bluetoothctl" <<'EOF'
#!/bin/sh

case "$*" in
    "show")
        cat <<'OUT'
Controller AA:BB:CC:DD:EE:FF (public)
    Name: IULinux Bluetooth
    Powered: yes
    Discoverable: no
OUT
        ;;
    "devices Connected")
        cat <<'OUT'
Device 11:22:33:44:55:66 Headphones
Device 22:33:44:55:66:77 Mouse
OUT
        ;;
    *)
        exit 0
        ;;
esac
EOF


chmod 0755 \
    "$TMP/nmcli" \
    "$TMP/ip" \
    "$TMP/rfkill" \
    "$TMP/bluetoothctl"


echo '--- complete connectivity stack ---'

IULINUX_NMCLI="$TMP/nmcli" \
IULINUX_IP="$TMP/ip" \
IULINUX_RFKILL="$TMP/rfkill" \
IULINUX_BLUETOOTHCTL="$TMP/bluetoothctl" \
"$HELPER" \
    >"$TMP/report.json"

python3 - "$TMP/report.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert (
    data["network_provider"]
    == "NetworkManager"
)

assert (
    data["network_manager_available"]
    is True
)

assert data["wifi_available"] is True
assert data["wifi_enabled"] is True

primary = data["primary_network"]

assert primary["interface"] == "wlan0"
assert primary["type"] == "wifi"
assert primary["connected"] is True
assert primary["connection"] == "IULinux Lab"

assert primary["ipv4"] == [
    "192.168.1.50/24"
]

assert (
    data["bluetooth_provider"]
    == "BlueZ"
)

bluetooth = data["bluetooth"]

assert bluetooth["available"] is True
assert bluetooth["powered"] is True
assert bluetooth["soft_blocked"] is False
assert bluetooth["hard_blocked"] is False
assert bluetooth["connected_count"] == 2

print(
    "[PASS] NetworkManager status parsed"
)

print(
    "[PASS] IP address metadata parsed"
)

print(
    "[PASS] BlueZ controller status parsed"
)

print(
    "[PASS] connected Bluetooth devices counted"
)
PY

complete_rc=$?


echo
echo '--- missing runtime services must fail soft ---'

IULINUX_NMCLI="$TMP/missing-nmcli" \
IULINUX_IP="$TMP/missing-ip" \
IULINUX_RFKILL="$TMP/missing-rfkill" \
IULINUX_BLUETOOTHCTL="$TMP/missing-bluetoothctl" \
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

assert (
    data["network_manager_available"]
    is False
)

assert (
    data["primary_network"]
    is None
)

assert (
    data["bluetooth"]["available"]
    is False
)

print(
    "[PASS] unavailable services fail soft"
)
PY

missing_rc=$?


echo
echo '=== CONNECTIVITY TEST RESULT ==='

printf \
'complete=%s missing=%s\n' \
    "$complete_rc" \
    "$missing_rc"

if [[ "$complete_rc" -eq 0 ]] &&
   [[ "$missing_rc" -eq 0 ]]; then

    echo '[PASS] IULinux connectivity detector'
    exit 0
fi

exit 1
