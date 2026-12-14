"""No hardware writes: exercise range enforcement and mocked apply paths."""
import ast
import contextlib
import importlib.machinery
import importlib.util
import io
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'overlay/usr/lib/iulinux'
loader = importlib.machinery.SourceFileLoader('adaptive_processor_writer', str(SOURCE / 'iulinux-processor-power-control'))
spec = importlib.util.spec_from_loader(loader.name, loader)
writer = importlib.util.module_from_spec(spec)
loader.exec_module(writer)


def policy(minimum=10, maximum=None, step=1):
    result = {'min': minimum, 'step': step, 'max_source': 'detected-role'}
    if maximum is not None:
        result['max'] = maximum
    return result


def detected(minimum=5, maximum=30, source='selected-explicit-max'):
    return {'min_w': minimum, 'max_w': maximum, 'max_source': source}


class TestAdaptiveProcessorEnforcement(unittest.TestCase):
    def test_low_power(self):
        self.assertEqual(writer.effective_range(policy(3, 12), detected(4, 15)), (4, 12, 1))

    def test_high_power(self):
        self.assertEqual(writer.effective_range(policy(60, 400, 5), detected(45, 500)), (60, 400, 5))

    def test_explicit_policy_ceiling(self):
        self.assertEqual(writer.effective_range(policy(10, 22), detected(5, 90)), (10, 22, 1))

    def test_hardware_ceiling_and_step_lattice(self):
        self.assertEqual(writer.effective_range(policy(10, 50, 4), detected(12.1, 26.9)), (13, 25, 4))

    def test_peer_needs_explicit_policy_ceiling(self):
        with self.assertRaises(ValueError):
            writer.effective_range(policy(), detected(source='peer-role-limit'))
        self.assertEqual(writer.effective_range(policy(maximum=20), detected(source='peer-role-limit')), (10, 20, 1))

    def test_missing_hardware_minimum_uses_policy(self):
        self.assertEqual(writer.effective_range(policy(), detected(minimum=None)), (10, 30, 1))

    def test_invalid_inputs(self):
        for p, d in [(policy(31), detected()), (policy(step=1.5), detected()),
                     (policy(), detected(maximum=float('nan'))), (policy(), detected(source='unknown')),
                     (policy(), detected(minimum=-1)), (policy(), detected(maximum=True))]:
            with self.subTest(p=p, d=d), self.assertRaises(ValueError):
                writer.effective_range(p, d)

    def test_recommended_cannot_bypass_ceiling(self):
        report = {'policy': {'session_control': {'custom': {'pl1_w': policy(maximum=20), 'pl2_w': policy(maximum=40)}}}}
        status = {'control_ranges': {'pl1_w': detected(maximum=50), 'pl2_w': detected(maximum=60)}}
        with patch.object(writer, 'require_policy', return_value=(report, 21, 40)), \
             patch.object(writer, 'require_status', return_value=(status, {})), \
             patch.object(writer, 'apply_target') as apply, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                writer.apply_recommended()
            apply.assert_not_called()

    def test_valid_recommended_reaches_writer(self):
        report = {'policy': {'session_control': {'custom': {'pl1_w': policy(maximum=20), 'pl2_w': policy(maximum=40)}}}}
        status = {'control_ranges': {'pl1_w': detected(maximum=50), 'pl2_w': detected(maximum=60)}}
        with patch.object(writer, 'require_policy', return_value=(report, 20, 40)), \
             patch.object(writer, 'require_status', return_value=(status, {})), \
             patch.object(writer, 'apply_target') as apply:
            writer.apply_recommended()
            apply.assert_called_once_with(report, {}, 20, 40, 'recommended')

    def test_final_pair_mismatch_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            p1, p2 = Path(tmp)/'pl1', Path(tmp)/'pl2'
            p1.write_text('10000000'); p2.write_text('20000000')
            domain = {'constraints': [{'role':'sustained','index':0}, {'role':'short-term','index':1}]}
            original = writer.apply_pair
            calls = []
            def interfere(a,b,x,y,**kwargs):
                original(a,b,x,y,**kwargs)
                calls.append((x,y))
                if len(calls) == 1:
                    a.write_text('11000000')
            with patch.object(writer,'control_path',side_effect=lambda d,i: [p1,p2][i]), \
                 patch.object(writer,'apply_pair',side_effect=interfere), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    writer.apply_target({},domain,12,24,'custom')
                self.assertEqual(error.exception.code,70)
            self.assertEqual((p1.read_text().strip(),p2.read_text().strip()),('10000000','20000000'))

    def test_ui_writer_range_algorithm_parity(self):
        tree = ast.parse((ROOT / 'packaging/iulinux-desktop/rootfs/usr/lib/iulinux' / 'settings/main.py').read_text())
        ui = next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_processorEffectiveRange')
        for name in ('positive_power','whole_positive','effective_range'):
            nested = next(n for n in ui.body if isinstance(n,ast.FunctionDef) and n.name==name)
            backend = next(n for n in ast.parse((SOURCE/'iulinux-processor-power-control').read_text()).body if isinstance(n,ast.FunctionDef) and n.name==name)
            self.assertEqual(ast.dump(nested),ast.dump(backend))
