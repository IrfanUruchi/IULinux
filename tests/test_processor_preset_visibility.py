import ast
import json
import math
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux/settings/main.py'
NAMES = {'processorPresetsJson', 'loadProcessorPreset', 'processorPowerPairValid', '_validatedProcessorPreset'}
methods = []
for node in ast.walk(ast.parse(SOURCE.read_text())):
    if isinstance(node, ast.FunctionDef) and node.name in NAMES:
        node.decorator_list = [ast.Name(id='property', ctx=ast.Load())] if node.name == 'processorPresetsJson' else []
        methods.append(node)
assert len(methods) == len(NAMES)
cls = ast.ClassDef(name='Fixture', bases=[], keywords=[], body=methods, decorator_list=[])
ns = {'json': json, 'math': math}
exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])), str(SOURCE), 'exec'), ns)
class Settings:
    def __init__(self, data): self.data = data
    def value(self, key, default, type=str): return self.data.get(key, default)
class Harness(ns['Fixture']):
    processorPowerSessionControlAvailable = True
    processorPowerCustomPl1Min = 5
    processorPowerCustomPl1Max = 45
    processorPowerCustomPl2Min = 5
    processorPowerCustomPl2Max = 90
    def __init__(self, values): self.data = {f'key/slot{i}': json.dumps(v) for i,v in enumerate(values)}
    def _processorPresetStorageKey(self): return 'key'
    def _processorPresetSettings(self): return Settings(self.data)
    def _processorEffectiveRanges(self): return [(5,self.processorPowerCustomPl1Max,1),(5,self.processorPowerCustomPl2Max,1)]
    def _refreshProcessorLimitsForAction(self): pass
class PresetVisibilityTests(unittest.TestCase):
    def setUp(self): self.ui = Harness([{'pl1_w':16,'pl2_w':39},{'pl1_w':84,'pl2_w':101},{'pl1_w':175,'pl2_w':175}])
    def test_preserves_out_of_range(self):
        before = dict(self.ui.data)
        a,b,c = json.loads(self.ui.processorPresetsJson)
        self.assertEqual(a,dict(pl1_w=16,pl2_w=39,available=True))
        self.assertEqual(b,dict(pl1_w=84,pl2_w=101,available=False))
        self.assertEqual(c,dict(pl1_w=175,pl2_w=175,available=False))
        self.assertEqual(before,self.ui.data)
    def test_load_rejects_blocked(self):
        self.assertIsNone(json.loads(self.ui.loadProcessorPreset(1)))
        self.assertIsNone(json.loads(self.ui.loadProcessorPreset(2)))
        self.assertEqual(json.loads(self.ui.loadProcessorPreset(0)),dict(pl1_w=16,pl2_w=39))
    def test_range_change_is_reversible(self):
        self.ui.processorPowerCustomPl1Max = 100
        self.ui.processorPowerCustomPl2Max = 110
        self.assertTrue(json.loads(self.ui.processorPresetsJson)[1]['available'])
        self.ui.processorPowerCustomPl1Max = 45
        self.assertFalse(json.loads(self.ui.processorPresetsJson)[1]['available'])
    def test_malformed_presets_still_rejected(self):
        for value in [True, -1, 1.5, float('inf'), 100]:
            self.ui.data['key/slot0'] = json.dumps(dict(pl1_w=value,pl2_w=39))
            self.assertIsNone(json.loads(self.ui.processorPresetsJson)[0])
    def test_fresh_validation_on_load(self):
        self.ui._refreshProcessorLimitsForAction = lambda: setattr(self.ui,'processorPowerCustomPl1Max',10)
        self.assertIsNone(json.loads(self.ui.loadProcessorPreset(0)))
