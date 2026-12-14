#!/usr/bin/python3
"""Read-only regression tests for IULinux PackageKit transaction policy.

Reads the real source, executes *only* pure validation functions in memory.
Never imports GI, opens D-Bus, or starts PackageKit transactions.
"""
import ast
from pathlib import Path
import sys

project = Path(__file__).resolve().parents[1]
source = project / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/appstore/packagekit_apply.py'
if not source.is_file():
    # During staging, the file lives under build/appstore-09k0.XXXX.
    project = Path(__file__).resolve().parents[2]
    source = project / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/appstore/packagekit_apply.py'
text = source.read_text(encoding='utf-8')
tree = ast.parse(text)
needed = {'refuse', 'signature', '_canonical_apt_identity', 'validate_plan'}
found = {node.name: node for node in tree.body
         if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in needed}
if set(found) != needed:
    raise SystemExit('[FAIL] Transaction validation functions changed; review required')

# Prevent accidentally executing imported top-level module code or D-Bus methods.
program = ast.Module(body=[found[name] for name in
                            ('refuse', 'signature', '_canonical_apt_identity', 'validate_plan')],
                     type_ignores=[])
namespace = {'SUCCESS': 1, 'INSTALLING': 12, 'REMOVING': 13, 'MAX_ROWS': 600}
exec(compile(ast.fix_missing_locations(program), str(source), 'exec'), namespace)
validate = namespace['validate_plan']


def plan(action, package, resolved, ids, info):
    return dict(action=action, requested_package=package,
                resolved_package_id=resolved, transaction_exit_code=1,
                simulated=True, read_only=True, package_count=len(ids),
                packages=[dict(package_id=i, info_code=info) for i in ids])


def refused(action, package, before, after):
    try:
        validate(action, package, before, after)
    except RuntimeError:
        return
    raise AssertionError('Unsafe transaction plan accepted')

install_id = 'kcalc;25.12.3-0ubuntu1;amd64;ubuntu-resolute-universe'
install_row = 'kcalc;25.12.3-0ubuntu1;amd64;+manual:ubuntu-resolute-universe'
good = plan('install', 'kcalc', install_id, [install_row], 12)
assert validate('install', 'kcalc', good, good) == install_id

for wrong in (
    'kcalc;25.12.4-0ubuntu1;amd64;+manual:ubuntu-resolute-universe',
    'kcalc;25.12.3-0ubuntu1;arm64;+manual:ubuntu-resolute-universe',
    'kcalc;25.12.3-0ubuntu1;amd64;+manual:ubuntu-resolute-main',
    'other;25.12.3-0ubuntu1;amd64;+manual:ubuntu-resolute-universe',
    'kcalc;25.12.3-0ubuntu1;amd64;+manual:third-party',
):
    refused('install', 'kcalc', plan('install', 'kcalc', install_id, [wrong], 12),
            plan('install', 'kcalc', install_id, [wrong], 12))

refused('install', 'kcalc', good,
        plan('install', 'kcalc', install_id, [install_row, install_row], 12))
refused('install', 'kcalc', good,
        plan('install', 'kcalc', install_id, [install_row], 13))
refused('install', 'kcalc', good,
        plan('install', 'kcalc', install_id.replace('25.12.3', '25.12.4'), [install_row], 12))
refused('remove', 'kcalc', good, good)

remove_id = 'kcalc;25.12.3-0ubuntu1;amd64;auto:ubuntu-resolute-universe'
remove = plan('remove', 'kcalc', remove_id, [remove_id], 13)
assert validate('remove', 'kcalc', remove, remove) == remove_id
refused('remove', 'kcalc', remove,
        plan('remove', 'kcalc', remove_id,
             [remove_id, 'dolphin;25.12.3;amd64;auto:ubuntu-resolute-universe'], 13))

# These are direct source contract checks, not executable package writes.
assert 'if not transactions_available():' in text
assert 'run_transaction(action, identity)' in text
assert text.index('validate_plan(action, package, previous, fresh)') < text.index('run_transaction(action, identity)')
assert "else GLib.Variant('(tasbb)', (0, [package_id], False, False))" in text
assert "'interactive=true'" in text
assert "GLib.Variant('(tas)', (ONLY_TRUSTED, [package_id]))" in text
assert "'/usr/bin/apt'" not in text
print('[PASS] Package identity, versions, architecture and repositories validated')
print('[PASS] Changed/duplicate dependency plans and extra removals rejected')
print('[PASS] Installed/live-session gate, PackageKit/Polkit and no-autoremove contract retained')
print('[PASS] No PackageKit transaction or system mutation performed')
