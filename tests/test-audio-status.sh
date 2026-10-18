#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-audio-status"

TMP="$(mktemp -d)"

trap \
    'rm -rf "$TMP"' \
    EXIT


cat >"$TMP/pactl" <<'EOF'
#!/bin/sh

case "$*" in
    "info")
        cat <<'OUT'
Server String: /run/user/1000/pulse/native
Server Protocol Version: 35
Server Name: PulseAudio (on PipeWire 1.6.2)
Default Sink: alsa_output.test.stereo
Default Source: alsa_input.test.stereo
OUT
        ;;

    "--format=json list sinks")
        cat <<'JSON'
[
  {
    "name": "alsa_output.test.stereo",
    "description": "Built-in Audio Speakers",
    "driver": "PipeWire",
    "state": "RUNNING",
    "mute": false,
    "volume": {
      "front-left": {
        "value_percent": "40%"
      },
      "front-right": {
        "value_percent": "60%"
      }
    },
    "active_port": {
      "name": "analog-output-speaker",
      "description": "Speakers"
    }
  },
  {
    "name": "hdmi_output.test",
    "description": "HDMI Audio",
    "driver": "PipeWire",
    "state": "SUSPENDED",
    "mute": true,
    "volume": {
      "front-left": {
        "value_percent": "30%"
      }
    }
  }
]
JSON
        ;;

    "--format=json list sources")
        cat <<'JSON'
[
  {
    "name": "alsa_input.test.stereo",
    "description": "Built-in Microphone",
    "driver": "PipeWire",
    "state": "IDLE",
    "mute": false,
    "volume": {
      "front-left": {
        "value_percent": "75%"
      }
    },
    "active_port": {
      "name": "analog-input-mic",
      "description": "Internal Microphone"
    }
  }
]
JSON
        ;;

    "get-default-sink")
        echo alsa_output.test.stereo
        ;;

    "get-default-source")
        echo alsa_input.test.stereo
        ;;

    *)
        exit 1
        ;;
esac
EOF

chmod 0755 \
    "$TMP/pactl"


echo '--- complete PipeWire-compatible audio stack ---'

IULINUX_PACTL="$TMP/pactl" \
"$HELPER" \
    >"$TMP/audio.json"

python3 - "$TMP/audio.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["available"] is True
assert data["provider"] == "PipeWire"

assert data["output_count"] == 2
assert data["input_count"] == 1

output = data[
    "default_output"
]

audio_input = data[
    "default_input"
]

assert (
    output["description"]
    == "Built-in Audio Speakers"
)

assert (
    output["volume_percent"]
    == 50.0
)

assert output["muted"] is False

assert (
    output["port"]
    == "Speakers"
)

assert (
    audio_input["description"]
    == "Built-in Microphone"
)

assert (
    audio_input["volume_percent"]
    == 75.0
)

print(
    "[PASS] PipeWire provider detected"
)

print(
    "[PASS] default output parsed"
)

print(
    "[PASS] channel volume normalized"
)

print(
    "[PASS] default microphone parsed"
)

print(
    "[PASS] audio device counts parsed"
)
PY

complete_rc=$?


echo
echo '--- unavailable audio session must fail soft ---'

IULINUX_PACTL="$TMP/missing-pactl" \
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
assert data["output_count"] == 0
assert data["input_count"] == 0
assert data["default_output"] is None
assert data["default_input"] is None

print(
    "[PASS] unavailable audio session fails soft"
)
PY

missing_rc=$?


echo
echo '=== AUDIO TEST RESULT ==='

printf \
'complete=%s missing=%s\n' \
    "$complete_rc" \
    "$missing_rc"

if [[ "$complete_rc" -eq 0 ]] &&
   [[ "$missing_rc" -eq 0 ]]; then

    echo '[PASS] IULinux audio detector'
    exit 0
fi

exit 1
