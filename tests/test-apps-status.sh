#!/bin/bash

set +e
set +o pipefail

ROOT="$(
    cd "$(dirname "${BASH_SOURCE[0]}")/.." &&
    pwd
)"

HELPER="$ROOT/overlay/usr/lib/iulinux/iulinux-apps-status"

TMP="$(mktemp -d)"

trap \
    'rm -rf "$TMP"' \
    EXIT


cat >"$TMP/appstreamcli" <<'EOF'
#!/bin/sh

case "$1" in
    status)
        cat <<'TXT'
AppStream Status:
Version: 1.1.2
Summary:
✔ We have information on 2638 software components.
TXT
        ;;

    search)
        case "$2" in
            krita)
                cat <<'TXT'
Identifier: org.kde.krita [desktop-application]
Name: Krita
Summary: Digital Painting, Creative Freedom
Package: krita
Homepage: https://www.krita.org/
Icon: krita_krita.png
TXT
                ;;

            blender)
                cat <<'TXT'
Identifier: blender.desktop [desktop-application]
Name: Blender
Summary: 3D modeling, animation and rendering
Package: blender
Icon: blender_blender.png
TXT
                ;;

            inkscape)
                cat <<'TXT'
Identifier: org.inkscape.Inkscape [desktop-application]
Name: Inkscape
Summary: Vector Graphics Editor
Package: inkscape
Icon: inkscape_org.inkscape.Inkscape.png
TXT
                ;;

            gimp)
                cat <<'TXT'
Identifier: org.gimp.GIMP [desktop-application]
Name: GNU Image Manipulation Program
Summary: High-end image creation and manipulation
Package: gimp
Icon: gimp_gimp.png
TXT
                ;;

            kdenlive)
                cat <<'TXT'
Identifier: org.kde.kdenlive.desktop [desktop-application]
Name: Kdenlive
Summary: Video editor
Package: kdenlive
Icon: kdenlive_kdenlive.png
TXT
                ;;

            audacity)
                cat <<'TXT'
Identifier: org.audacityteam.Audacity [desktop-application]
Name: Audacity
Summary: Audio editing and recording
Package: audacity
Icon: audacity_audacity.png
TXT
                ;;
        esac
        ;;
esac

exit 0
EOF

chmod 0755 \
    "$TMP/appstreamcli"


cat >"$TMP/apt-cache" <<'EOF'
#!/bin/sh

pkg="$2"

case "$pkg" in
    krita)
        version='1:6.0.1-test'
        ;;
    blender)
        version='5.0.1-test'
        ;;
    inkscape)
        version='1.4.3-test'
        ;;
    gimp)
        version='3.2.2-test'
        ;;
    kdenlive)
        version='4:25.12.3-test'
        ;;
    audacity)
        version='3.7.7-test'
        ;;
    *)
        version='(none)'
        ;;
esac

printf '%s:\n' "$pkg"
printf '  Candidate: %s\n' "$version"
EOF

chmod 0755 \
    "$TMP/apt-cache"


cat >"$TMP/dpkg-query" <<'EOF'
#!/bin/sh

pkg="$3"

if [ "$pkg" = "krita" ]; then
    printf '%s' 'install ok installed'
    exit 0
fi

exit 1
EOF

chmod 0755 \
    "$TMP/dpkg-query"


cat >"$TMP/apt" <<'EOF'
#!/bin/sh

cat <<'TXT'
Listing...
iulinux-desktop/resolute-alpha 0.1-test all [upgradable]
plasma-workspace/resolute-updates 6.6.6 amd64 [upgradable]
libc6/resolute-updates 2.43 amd64 [upgradable]
TXT

exit 0
EOF

chmod 0755 \
    "$TMP/apt"


for name in \
    plasma-discover \
    fwupdmgr
do
    cat >"$TMP/$name" <<'EOF'
#!/bin/sh
exit 0
EOF

    chmod 0755 \
        "$TMP/$name"
done


echo '--- complete catalog ---'

IULINUX_APPSTREAMCLI="$TMP/appstreamcli" \
IULINUX_APT_CACHE="$TMP/apt-cache" \
IULINUX_DPKG_QUERY="$TMP/dpkg-query" \
IULINUX_APT="$TMP/apt" \
IULINUX_DISCOVER="$TMP/plasma-discover" \
IULINUX_FWUPDMGR="$TMP/fwupdmgr" \
IULINUX_REBOOT_REQUIRED="$TMP/reboot-required" \
"$HELPER" \
    >"$TMP/apps.json"

python3 - "$TMP/apps.json" <<'PY'
import json
import sys

with open(
    sys.argv[1],
    encoding="utf-8",
) as handle:
    data = json.load(handle)

assert data["schema_version"] == 1
assert data["catalog_available"] is True
assert data["catalog_components"] == 2638

assert data["featured_count"] == 6

apps = {
    item["package"]:
        item
    for item in data["featured"]
}

assert apps["krita"]["installed"] is True

assert (
    apps["krita"]["component_id"]
    == "org.kde.krita"
)

assert apps["blender"]["installed"] is False

assert (
    data["updates"]["count"]
    == 3
)

assert (
    data["updates"]["iulinux_count"]
    == 1
)

assert data["reboot_required"] is False
assert data["discover_available"] is True
assert data["firmware_tool_available"] is True

print("[PASS] AppStream catalog count parsed")
print("[PASS] curated applications resolved")
print("[PASS] installed state detected")
print("[PASS] update summary parsed")
print("[PASS] provider capability state parsed")
PY

complete_rc=$?


echo
echo '--- missing providers must fail soft ---'

IULINUX_APPSTREAMCLI="$TMP/missing-appstream" \
IULINUX_APT_CACHE="$TMP/missing-apt-cache" \
IULINUX_DPKG_QUERY="$TMP/missing-dpkg-query" \
IULINUX_APT="$TMP/missing-apt" \
IULINUX_DISCOVER="$TMP/missing-discover" \
IULINUX_FWUPDMGR="$TMP/missing-fwupd" \
IULINUX_REBOOT_REQUIRED="$TMP/missing-reboot" \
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

assert data["catalog_available"] is False
assert data["catalog_components"] == 0
assert data["featured"] == []
assert data["updates"]["count"] == 0
assert data["discover_available"] is False
assert data["firmware_tool_available"] is False

print("[PASS] unavailable catalog fails soft")
PY

missing_rc=$?


echo
echo '=== APP STATUS TEST RESULT ==='

printf \
'complete=%s missing=%s\n' \
    "$complete_rc" \
    "$missing_rc"

if [[ "$complete_rc" -eq 0 ]] &&
   [[ "$missing_rc" -eq 0 ]]; then

    echo '[PASS] IULinux apps status helper'
    exit 0
fi

exit 1
