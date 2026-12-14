#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/overlay"
DEST="$ROOT/packaging/iulinux-desktop/rootfs"
assets=(
    usr/share/aurorae/themes/IULinuxPremium
    usr/share/icons/hicolor/512x512/apps/iulinux.png
    usr/share/pixmaps/iulinux-logo.png
    usr/share/sddm/themes/iulinux
    usr/share/wallpapers/IULinux
    usr/share/sddm/faces/iulinux.face.icon
)
for rel in "${assets[@]}"; do
    [[ -e "$rel" || -L "$rel" ]] || { echo "[FAIL] Missing asset: $rel" >&2; exit 1; }
done
# Copy local asset bytes, not a reconstructed approximation. Never overwrite
# an existing package file; the ownership gate rejects mismatched mirrors.
cp -a --update=none --parents -- "${assets[@]}" "$DEST/"
cd "$ROOT"
python3 -B scripts/check-desktop-deployment.py
python3 -B scripts/check-package-ownership.py
