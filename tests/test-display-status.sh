#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-display-status"

TMP="$(mktemp -d)"

trap \
    'rm -rf "$TMP"' \
    EXIT

DRM="$TMP/drm"

mkdir -p \
    "$DRM/card0-eDP-1" \
    "$DRM/card0-HDMI-A-1"

printf '%s\n' \
    connected \
    >"$DRM/card0-eDP-1/status"

printf '%s\n' \
    enabled \
    >"$DRM/card0-eDP-1/enabled"

printf '%s\n' \
    2560x1600 \
    1920x1200 \
    >"$DRM/card0-eDP-1/modes"

printf '%s\n' \
    disconnected \
    >"$DRM/card0-HDMI-A-1/status"

printf '%s\n' \
    disabled \
    >"$DRM/card0-HDMI-A-1/enabled"

cat >"$TMP/kscreen-doctor" <<'KS'
#!/bin/sh

cat <<'JSON'
{
  "outputs": [
    {
      "name": "eDP-1",
      "connected": true,
      "enabled": true,
      "priority": 1,
      "mode": {
        "width": 2560,
        "height": 1600,
        "refreshRate": 240000
      },
      "scale": 1.25,
      "transform": "Normal"
    }
  ]
}
JSON
KS

chmod 0755 \
    "$TMP/kscreen-doctor"


echo '--- KScreen session data ---'

IULINUX_DRM_ROOT="$DRM" \
IULINUX_KSCREEN_DOCTOR="$TMP/kscreen-doctor" \
"$HELPER" \
    >"$TMP/kscreen.json"

python3 - "$TMP/kscreen.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["provider"] == "KScreen"
assert data["session_data"] is True
assert data["connected_count"] == 1

outputs = data["outputs"]

assert len(outputs) >= 1

display = next(
    item
    for item in outputs
    if item["connector"]
    == "eDP-1"
)

assert display["primary"] is True
assert display["width"] == 2560
assert display["height"] == 1600
assert display["refresh_hz"] == 240.0
assert display["scale"] == 1.25

print(
    "[PASS] live-session display data parsed"
)
PY

kscreen_rc=$?


echo
echo '--- DRM fallback ---'

IULINUX_DRM_ROOT="$DRM" \
IULINUX_KSCREEN_DOCTOR="$TMP/missing-doctor" \
"$HELPER" \
    >"$TMP/drm.json"

python3 - "$TMP/drm.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["provider"] == "DRM"
assert data["session_data"] is False
assert data["connected_count"] == 1

display = next(
    item
    for item in data["outputs"]
    if item["connector"]
    == "card0-eDP-1"
)

assert display["connected"] is True
assert display["mode_count"] == 2

print(
    "[PASS] DRM fallback works without graphical session"
)
PY

drm_rc=$?


echo
echo '=== DISPLAY TEST RESULT ==='

printf \
'kscreen=%s drm=%s\n' \
    "$kscreen_rc" \
    "$drm_rc"

if [[ "$kscreen_rc" -eq 0 ]] &&
   [[ "$drm_rc" -eq 0 ]]; then

    echo '[PASS] IULinux display detector'
    exit 0
fi

exit 1
