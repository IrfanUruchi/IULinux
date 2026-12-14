#!/usr/bin/env python3
"""Reject collateral package changes in an APT simulation for the image build."""
import re
import sys


def check(lines, allowed):
    for line in lines:
        fields = line.split()
        if not fields or fields[0] not in {'Inst', 'Conf', 'Remv', 'Purg'}:
            continue
        if len(fields) < 2 or not re.fullmatch(r'[a-z0-9][a-z0-9+.-]*(?::[a-z0-9-]+)?', fields[1]):
            raise ValueError('Malformed simulated package operation: ' + line.rstrip())
        if fields[0] not in {'Remv', 'Purg'} or fields[1].split(':', 1)[0] not in allowed:
            raise ValueError('Unexpected simulated package operation: ' + line.rstrip())


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit('[FAIL] Explicit retirement allowlist required')
    try:
        check(sys.stdin, set(sys.argv[1:]))
    except ValueError as exc:
        sys.exit('[FAIL] ' + str(exc))
    print('[PASS] No unexpected package operations in retirement simulation')
