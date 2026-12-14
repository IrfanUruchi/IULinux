"""Source contract for the transitional package migration."""
from pathlib import Path

PKG = 'packaging/iulinux-desktop/rootfs'

def assert_contract(test, root, rel):
    rel = Path(rel).as_posix()
    a, b = root / 'overlay' / rel, root / PKG / rel
    if rel == 'usr/lib/iulinux/iulinux-firmware-status':
        test.assertFalse(a.exists() or a.is_symlink(), rel)
        test.assertFalse(b.exists() or b.is_symlink(), rel)
        b = root / 'packaging/iulinux-system/rootfs' / rel
        test.assertTrue(b.is_file() and not b.is_symlink(), rel)
    elif rel.startswith(('usr/lib/iulinux/settings/', 'usr/lib/iulinux/appstore/')):
        test.assertFalse(a.exists() or a.is_symlink(), rel)
        test.assertTrue(b.is_file() and not b.is_symlink(), rel)
    else:
        test.assertEqual(a.read_bytes(), b.read_bytes(), rel)
