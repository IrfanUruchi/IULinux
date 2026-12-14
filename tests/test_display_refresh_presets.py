import importlib.machinery
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from package_source_contract import assert_contract

ROOT = Path(__file__).resolve().parents[1]
REL = Path('usr/lib/iulinux')
HELPER = ROOT / 'overlay' / REL / 'iulinux-display-status'
loader = importlib.machinery.SourceFileLoader('display_status', str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
display = importlib.util.module_from_spec(spec)
loader.exec_module(display)


class TestDisplayRefresh(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        connector = self.root / 'card0-eDP-1'
        connector.mkdir()
        (connector / 'status').write_text('connected\n')
        (connector / 'edid').write_bytes(bytes.fromhex('00ffffffffffff00') + bytes(120))
        self.raw = {'id': 1, 'name': 'eDP-1', 'connected': True, 'enabled': True,
                    'currentModeId': '1', 'replicationSource': 0, 'modes': [
            {'id': '1', 'size': {'width': 2560, 'height': 1600}, 'refreshRate': 59.94},
            {'id': '2', 'size': {'width': 2560, 'height': 1600}, 'refreshRate': 239.76},
            {'id': '3', 'size': {'width': 1920, 'height': 1080}, 'refreshRate': 144},
        ]}
        self.calls = []
        self.events = []

    def read(self):
        return [display.parse_kscreen_output(self.raw, self.root)]

    def request(self):
        o = self.read()[0]
        return {'connector': o['connector'], 'identity': o['identity'],
                'current': o['current_mode'], 'target': o['refresh_modes'][1]}

    def set_mode(self, oid, mid):
        self.calls.append((oid, mid))
        self.raw['currentModeId'] = mid

    def trial(self, choice, request=None, setter=None):
        return display.trial(request or self.request(), self.read, setter or self.set_mode,
                             lambda _: choice, self.events.append)

    def test_real_nested_kscreen_modes(self):
        o = self.read()[0]
        self.assertEqual((o['width'], o['height'], o['refresh_hz']), (2560, 1600, 59.94))
        self.assertEqual([m['refresh_hz'] for m in o['refresh_modes']], [59.94, 239.76])
        self.assertTrue(o['refresh_editable'])

    def test_bad_or_duplicate_modes(self):
        self.raw['modes'] += [self.raw['modes'][1], {'id': 'bad.mode', 'width': 2560,
                              'height': 1600, 'refreshRate': 240}]
        self.assertFalse(self.read()[0]['refresh_editable'])
        self.assertIsNone(display.normalize_refresh(float('nan')))

    def test_missing_edid_and_mirror_block(self):
        self.raw['replicationSource'] = 2
        self.assertFalse(self.read()[0]['refresh_editable'])
        self.raw['replicationSource'] = 0
        (self.root / 'card0-eDP-1' / 'edid').unlink()
        self.assertFalse(self.read()[0]['refresh_editable'])

    def test_ambiguous_connector_identity(self):
        p = self.root / 'card1-eDP-1'; p.mkdir(); (p / 'status').write_text('connected')
        self.assertFalse(self.read()[0]['refresh_editable'])

    def test_keep(self):
        self.assertEqual(self.trial('keep')['state'], 'done')
        self.assertEqual(self.calls, [('1', '2')])
        self.assertEqual(self.events[0]['seconds'], 15)

    def test_timeout_or_revert(self):
        self.assertEqual(self.trial('revert')['state'], 'reverted')
        self.assertEqual(self.calls, [('1', '2'), ('1', '1')])

    def test_stale_and_cross_resolution_requests(self):
        req = self.request(); req['target'] = next(m for m in self.read()[0]['modes'] if m['id'] == '3')
        with self.assertRaises(ValueError): self.trial('keep', req)
        req = self.request(); req['identity'] = 'wrong'
        with self.assertRaises(ValueError): self.trial('keep', req)
        self.assertFalse(self.calls)

    def test_failed_application_readback(self):
        self.assertEqual(self.trial('keep', setter=lambda *_: None)['state'], 'reverted')
        self.assertFalse(self.events)

    def test_rollback_failure_visible(self):
        def setter(oid, mid):
            if mid == '1': raise RuntimeError('rollback failed')
            self.set_mode(oid, mid)
        self.assertEqual(self.trial('revert', setter=setter)['state'], 'error')

    def test_external_mode_change_not_overwritten(self):
        req = self.request()
        def changed(_):
            self.raw['currentModeId'] = '3'
            return 'revert'
        result = display.trial(req, self.read, self.set_mode, changed, self.events.append)
        self.assertEqual(result['state'], 'error')
        self.assertEqual(self.calls, [('1', '2')])

    def test_package_copies_match(self):
        for name in ('iulinux-display-status', 'settings/main.py', 'settings/pages/DisplayPage.qml'):
            assert_contract(self, ROOT, Path(REL) / name)


if __name__ == '__main__': unittest.main()
