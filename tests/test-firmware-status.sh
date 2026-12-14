#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$ROOT/packaging/iulinux-system/rootfs/usr/lib/iulinux/iulinux-firmware-status"

TMP="$(mktemp -d)"

trap \
    'rm -rf "$TMP"' \
    EXIT


cat >"$TMP/fwupdmgr" <<'EOF'
#!/bin/sh

case "$*" in
    *"--version"*)
        cat <<'TXT'
compile   org.freedesktop.fwupd 2.1.1
runtime   org.freedesktop.fwupd 2.1.1
TXT
        ;;

    *"get-remotes"*)
        cat <<'JSON'
{
  "Remotes": [
    {
      "Id": "vendor-directory",
      "Kind": "directory",
      "Enabled": true,
      "Mtime": 1900,
      "RefreshInterval": 0
    },
    {
      "Id": "lvfs-testing",
      "Kind": "download",
      "Enabled": false,
      "Mtime": -1,
      "RefreshInterval": 86400
    },
    {
      "Id": "lvfs",
      "Kind": "download",
      "Enabled": true,
      "Mtime": 1900,
      "RefreshInterval": 86400
    }
  ]
}
THIS IS FWUPDMGR HUMAN TRAILING OUTPUT
JSON
        ;;

    *"get-devices"*)
        cat <<'JSON'
{
  "Devices": [
    {
      "Name": "System Firmware",
      "DeviceId": "system-device",
      "Vendor": "Example",
      "Version": "1.0",
      "Flags": [
        "internal",
        "updatable",
        "supported",
        "require-ac",
        "needs-reboot"
      ]
    },
    {
      "Name": "UEFI dbx",
      "DeviceId": "dbx-device",
      "Vendor": "Example",
      "Version": "20260101",
      "Flags": [
        "internal",
        "updatable",
        "supported",
        "needs-reboot",
        "signed-payload"
      ]
    }
  ]
}
JSON
        ;;

    *"get-updates"*)
        cat <<'JSON'
{
  "Devices": [
    {
      "Name": "System Firmware",
      "DeviceId": "system-device",
      "Vendor": "Example",
      "Version": "1.0",
      "Flags": [
        "internal",
        "updatable",
        "supported",
        "require-ac",
        "needs-reboot"
      ],
      "Releases": [
        {
          "AppstreamId": "com.example.system.firmware",
          "ReleaseId": "123",
          "RemoteId": "lvfs",
          "Version": "2.0",
          "Protocol": "org.uefi.capsule",
          "Summary": "System firmware update",
          "Size": 26000000,
          "Flags": [
            "trusted-metadata",
            "is-upgrade"
          ]
        }
      ]
    },
    {
      "Name": "UEFI dbx",
      "DeviceId": "dbx-device",
      "Vendor": "Example",
      "Version": "20260101",
      "Flags": [
        "internal",
        "updatable",
        "supported",
        "needs-reboot",
        "signed-payload"
      ],
      "Releases": [
        {
          "AppstreamId": "com.example.dbx.firmware",
          "ReleaseId": "456",
          "RemoteId": "lvfs",
          "Version": "20260707",
          "Protocol": "org.uefi.dbx2",
          "Summary": "Secure Boot revocation update",
          "Size": 17000,
          "InstallDuration": 1,
          "Flags": [
            "trusted-metadata",
            "is-upgrade"
          ]
        }
      ]
    }
  ]
}
JSON
        ;;

    *)
        exit 1
        ;;
esac

exit 0
EOF

chmod 0755 \
    "$TMP/fwupdmgr"


echo '--- complete firmware state ---'

IULINUX_FWUPDMGR="$TMP/fwupdmgr" \
IULINUX_NOW=2000 \
"$HELPER" \
    >"$TMP/firmware.json"

python3 - "$TMP/firmware.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["schema_version"] == 1
assert data["available"] is True

assert (
    data["service_version"]
    == "2.1.1"
)

assert data["device_count"] == 2
assert data["supported_device_count"] == 2

assert data["lvfs_enabled"] is True
assert data["lvfs_testing_enabled"] is False

assert data["enabled_remote_count"] == 2

assert data["metadata_state"] == "fresh"
assert data["metadata_fresh"] is True
assert data["metadata_age_seconds"] == 100

assert data["remotes_trailing_output"] is True

assert data["update_count"] == 2

system = data["updates"][0]
dbx = data["updates"][1]

assert system["name"] == "System Firmware"
assert system["installed_version"] == "1.0"
assert system["available_version"] == "2.0"

assert system["require_ac"] is True
assert system["needs_reboot"] is True
assert system["supported"] is True

assert system["signed_payload"] is False
assert system["trusted_metadata"] is True
assert system["is_upgrade"] is True
assert system["reviewable"] is True

assert dbx["signed_payload"] is True
assert dbx["reviewable"] is False
assert dbx["secure_boot_database"] is True
assert data["pending_activation_count"] == 0

print("[PASS] tolerant fwupdmgr JSON parser")
print("[PASS] LVFS metadata freshness")
print("[PASS] firmware safety flags")
print("[PASS] trusted metadata kept separate from signed payload")
print("[PASS] review handoff eligibility")
PY

complete_rc=$?


echo
echo '--- missing fwupd must fail soft ---'

IULINUX_FWUPDMGR="$TMP/missing-fwupdmgr" \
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

assert data["available"] is False
assert data["update_count"] == 0
assert data["updates"] == []
assert data["metadata_state"] == "unavailable"

print("[PASS] unavailable fwupd fails soft")
PY

missing_rc=$?


echo
echo '=== FIRMWARE TEST RESULT ==='

printf \
'complete=%s missing=%s\n' \
    "$complete_rc" \
    "$missing_rc"

if [[ "$complete_rc" -eq 0 ]] &&
   [[ "$missing_rc" -eq 0 ]]; then

    echo '[PASS] IULinux firmware status helper'
    exit 0
fi

exit 1
