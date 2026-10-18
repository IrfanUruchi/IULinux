#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-storage-status"

TMP="$(mktemp -d)"

trap \
    'rm -rf "$TMP"' \
    EXIT


cat >"$TMP/lsblk" <<'EOF'
#!/bin/sh

cat <<'JSON'
{
  "blockdevices": [
    {
      "name": "loop0",
      "path": "/dev/loop0",
      "type": "loop",
      "size": 1000000,
      "rota": false,
      "rm": false,
      "ro": true
    },
    {
      "name": "nvme0n1",
      "path": "/dev/nvme0n1",
      "type": "disk",
      "size": 1000204886016,
      "model": "Test NVMe 1TB",
      "vendor": "Example",
      "tran": "nvme",
      "rota": false,
      "rm": false,
      "ro": false,
      "children": [
        {
          "name": "nvme0n1p1",
          "path": "/dev/nvme0n1p1",
          "type": "part",
          "size": 1073741824,
          "fstype": "vfat",
          "fsver": "FAT32",
          "label": "EFI",
          "mountpoints": [
            "/boot/efi"
          ],
          "ro": false
        },
        {
          "name": "nvme0n1p2",
          "path": "/dev/nvme0n1p2",
          "type": "part",
          "size": 998000000000,
          "fstype": "ext4",
          "fsver": "1.0",
          "label": "IULinux",
          "mountpoints": [
            "/"
          ],
          "ro": false
        }
      ]
    },
    {
      "name": "sda",
      "path": "/dev/sda",
      "type": "disk",
      "size": 64000000000,
      "model": "USB Flash",
      "vendor": "Example",
      "tran": "usb",
      "rota": false,
      "rm": true,
      "ro": false,
      "children": [
        {
          "name": "sda1",
          "path": "/dev/sda1",
          "type": "part",
          "size": 63900000000,
          "fstype": "exfat",
          "fsver": "1.0",
          "label": "TRANSFER",
          "mountpoints": [],
          "ro": false
        }
      ]
    }
  ]
}
JSON
EOF

chmod 0755 \
    "$TMP/lsblk"


echo '--- physical-drive inventory ---'

IULINUX_LSBLK="$TMP/lsblk" \
"$HELPER" \
    >"$TMP/storage.json"

python3 - "$TMP/storage.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["available"] is True
assert data["provider"] == "lsblk"

assert data["drive_count"] == 2
assert data["removable_count"] == 1
assert data["mounted_volume_count"] == 2

drives = data["drives"]

nvme = next(
    item
    for item in drives
    if item["name"]
    == "nvme0n1"
)

usb = next(
    item
    for item in drives
    if item["name"]
    == "sda"
)

assert nvme["kind"] == "NVMe SSD"
assert nvme["rotational"] is False
assert nvme["removable"] is False
assert nvme["volume_count"] == 2

root = next(
    item
    for item in nvme["volumes"]
    if "/"
    in item["mountpoints"]
)

assert root["filesystem"] == "ext4"
assert root["label"] == "IULinux"

assert usb["kind"] == "Removable drive"
assert usb["transport"] == "usb"
assert usb["removable"] is True

assert all(
    item["name"]
    != "loop0"
    for item in drives
)

print(
    "[PASS] physical drives detected"
)

print(
    "[PASS] loop devices excluded"
)

print(
    "[PASS] NVMe / removable classification works"
)

print(
    "[PASS] filesystem and mount metadata parsed"
)
PY

inventory_rc=$?


echo
echo '--- unavailable lsblk must fail soft ---'

IULINUX_LSBLK="$TMP/missing-lsblk" \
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
assert data["provider"] == "Unavailable"
assert data["drive_count"] == 0
assert data["drives"] == []

print(
    "[PASS] unavailable storage provider fails soft"
)
PY

missing_rc=$?


echo
echo '=== STORAGE DETECTOR TEST RESULT ==='

printf \
'inventory=%s missing=%s\n' \
    "$inventory_rc" \
    "$missing_rc"

if [[ "$inventory_rc" -eq 0 ]] &&
   [[ "$missing_rc" -eq 0 ]]; then

    echo '[PASS] IULinux storage detector'
    exit 0
fi

exit 1
