#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-appearance-status"

TMP="$(mktemp -d)"

trap \
    'rm -rf "$TMP"' \
    EXIT


mkdir -p \
    "$TMP/wallpapers/IULinux" \
    "$TMP/lookandfeel/com.iulinux.desktop" \
    "$TMP/xdg"

printf '{}\n' \
    >"$TMP/wallpapers/IULinux/metadata.json"


cat >"$TMP/kreadconfig6" <<'EOF'
#!/bin/sh

file=""
group=""
key=""

while [ "$#" -gt 0 ]
do
    case "$1" in
        --file)
            file="$2"
            shift 2
            ;;
        --group)
            group="$2"
            shift 2
            ;;
        --key)
            key="$2"
            shift 2
            ;;
        *)
            shift
            ;;
    esac
done

case "$file|$group|$key" in
    "kdeglobals|General|ColorScheme")
        echo IULinuxDark
        ;;
    "kdeglobals|KDE|widgetStyle")
        echo Breeze
        ;;
    "kdeglobals|Icons|Theme")
        echo breeze-dark
        ;;
    "kdeglobals|KDE|LookAndFeelPackage")
        echo com.iulinux.desktop
        ;;
    "kcminputrc|Mouse|cursorTheme")
        echo breeze_cursors
        ;;
    "plasmarc|Theme|name")
        echo breeze-dark
        ;;
    "kdeglobals|General|font")
        echo 'Noto Sans,10,-1,5,50,0,0,0,0,0'
        ;;
    "kdeglobals|General|menuFont")
        echo 'Noto Sans,10,-1,5,50,0,0,0,0,0'
        ;;
    "kdeglobals|General|toolBarFont")
        echo 'Noto Sans,10,-1,5,50,0,0,0,0,0'
        ;;
    "kdeglobals|General|smallestReadableFont")
        echo 'Noto Sans,9,-1,5,50,0,0,0,0,0'
        ;;
    *)
        exit 0
        ;;
esac
EOF

chmod 0755 \
    "$TMP/kreadconfig6"


echo '--- active IULinux theme ---'

IULINUX_KREADCONFIG6="$TMP/kreadconfig6" \
IULINUX_XDG_CONFIG_DIR="$TMP/xdg" \
IULINUX_WALLPAPER_ROOT="$TMP/wallpapers" \
IULINUX_LOOK_AND_FEEL_ROOT="$TMP/lookandfeel" \
"$HELPER" \
    >"$TMP/theme.json"

python3 - "$TMP/theme.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["available"] is True
assert data["provider"] == "KDE Plasma"

assert (
    data["look_and_feel"]
    == "com.iulinux.desktop"
)

assert (
    data["look_and_feel_available"]
    is True
)

assert data["iulinux_theme"] is True

assert (
    data["color_scheme"]
    == "IULinuxDark"
)

assert (
    data["widget_style"]
    == "Breeze"
)

assert (
    data["icon_theme"]
    == "breeze-dark"
)

assert (
    data["cursor_theme"]
    == "breeze_cursors"
)

assert (
    data["plasma_theme"]
    == "breeze-dark"
)

assert (
    data["font"].startswith(
        "Noto Sans,10"
    )
)

assert (
    data["iulinux_wallpaper_available"]
    is True
)

print(
    "[PASS] active IULinux theme detected"
)

print(
    "[PASS] color/icon/cursor/style state parsed"
)

print(
    "[PASS] font state parsed"
)

print(
    "[PASS] branded wallpaper availability detected"
)
PY

active_rc=$?


echo
echo '--- system-default fallback without kreadconfig6 ---'

cat >"$TMP/xdg/kdeglobals" <<'EOF'
[General]
ColorScheme=BreezeLight
widgetStyle=IncorrectLegacyStyle
font=Inter,11,-1,5,50,0,0,0,0,0

[Icons]
Theme=breeze

[KDE]
widgetStyle=Breeze
LookAndFeelPackage=org.kde.breeze.desktop
EOF

mkdir -p \
    "$TMP/lookandfeel/org.kde.breeze.desktop"

IULINUX_KREADCONFIG6="$TMP/missing-kreadconfig" \
IULINUX_XDG_CONFIG_DIR="$TMP/xdg" \
IULINUX_WALLPAPER_ROOT="$TMP/wallpapers" \
IULINUX_LOOK_AND_FEEL_ROOT="$TMP/lookandfeel" \
"$HELPER" \
    >"$TMP/fallback.json"

python3 - "$TMP/fallback.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["available"] is True

assert (
    data["color_scheme"]
    == "BreezeLight"
)

assert (
    data["widget_style"]
    == "Breeze"
)

assert (
    data["icon_theme"]
    == "breeze"
)

assert (
    data["look_and_feel"]
    == "org.kde.breeze.desktop"
)

assert data["iulinux_theme"] is False

print(
    "[PASS] system XDG fallback works"
)
PY

fallback_rc=$?


echo
echo '=== APPEARANCE TEST RESULT ==='

printf \
'active=%s fallback=%s\n' \
    "$active_rc" \
    "$fallback_rc"

if [[ "$active_rc" -eq 0 ]] &&
   [[ "$fallback_rc" -eq 0 ]]; then

    echo '[PASS] IULinux appearance detector'
    exit 0
fi

exit 1
