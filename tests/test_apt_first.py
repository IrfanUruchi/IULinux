import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
UPDATER = ROOT / "packaging/iulinux-update/rootfs/usr/bin/iulinux-update"


class AptFirstTests(unittest.TestCase):
    def invoke(self, mode, scenario="normal"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            text = UPDATER.read_text()
            # Override root authorization only inside a temporary test copy.
            anchor = 'if [[ "${EUID}" -ne 0 ]]; then'
            self.assertEqual(text.count(anchor), 1)
            text = text.replace(anchor, 'if false; then', 1)
            path = root / "updater"
            path.write_text(text)
            apt = root / "apt-get"
            apt.write_text('''#!/bin/bash
printf '%s\n' "$*" >> "$CALLS"
case "$*" in
    '-o APT::Update::Error-Mode=any update')
        [[ "$SCENARIO" != refresh-failure ]] || exit 100 ;;
    '-s --with-new-pkgs --no-remove upgrade')
        case "$SCENARIO" in
            resolver-failure) exit 100 ;;
            removal) echo 'Remv protected [1.0]' ;;
            purge) echo 'Purg protected [1.0]' ;;
            *) echo 'Inst security-fix (2.0)'; echo '1 not upgraded.' ;;
        esac ;;
    '--with-new-pkgs --no-remove upgrade')
        [[ "$SCENARIO" != execution-failure ]] || exit 100 ;;
    '-s full-upgrade') echo 'Remv example [1.0]' ;;
    *) echo 'Unexpected APT invocation' >&2; exit 99 ;;
esac
''')
            apt.chmod(0o755)
            log = root / "calls"
            env = {**os.environ, "PATH": str(root)+":/usr/bin:/bin",
                   "CALLS": str(log), "SCENARIO": scenario}
            result = subprocess.run(["/bin/bash", str(path), mode], env=env,
                                    capture_output=True, text=True, timeout=10)
            return result, log.read_text().splitlines()

    refresh = '-o APT::Update::Error-Mode=any update'
    preview = '-s --with-new-pkgs --no-remove upgrade'
    execute = '--with-new-pkgs --no-remove upgrade'

    def test_check_only(self):
        r, calls = self.invoke('check')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls, [self.refresh, self.preview])

    def test_nonremoval_upgrade(self):
        r, calls = self.invoke('upgrade')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls, [self.refresh, self.preview, self.execute])
        self.assertIn('held back', r.stdout)

    def test_refresh_failure_stops(self):
        for mode in ('check', 'upgrade'):
            r, calls = self.invoke(mode, 'refresh-failure')
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(calls, [self.refresh])

    def test_resolver_failure_stops(self):
        r, calls = self.invoke('upgrade', 'resolver-failure')
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(calls, [self.refresh, self.preview])

    def test_removal_and_purge_stop(self):
        for scenario in ('removal', 'purge'):
            r, calls = self.invoke('upgrade', scenario)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(calls, [self.refresh, self.preview])

    def test_execution_failure_not_success(self):
        r, calls = self.invoke('upgrade', 'execution-failure')
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn('Update Complete', r.stdout)
        self.assertEqual(calls, [self.refresh, self.preview, self.execute])

    def test_full_plan_never_executes(self):
        r, calls = self.invoke('plan-full')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(calls, ['-s full-upgrade'])
        self.assertIn('Remv example', r.stdout)
