import copy
import importlib.machinery
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_script(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = module
    loader.exec_module(module)
    return module


power = load_script('iulinux_power_automation_patch', ROOT / 'overlay/usr/lib/iulinux/iulinux-power-automation')
configure = load_script('iulinux_power_automation_configure_patch', ROOT / 'overlay/usr/lib/iulinux/iulinux-power-automation-configure')
DEFAULT = json.loads((ROOT / 'packaging/iulinux-desktop/rootfs/etc/iulinux/power-automation.json').read_text())


class TestPowerAutomationIntegration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'power-automation.json'
        self.path.write_text(json.dumps(DEFAULT))
        self.calls = []

    def service(self, enabled):
        self.calls.append(enabled)

    def update(self, config):
        # Test the true atomic write, with only the real-path ownership guard mocked.
        with patch.object(configure, 'require_protected_directory'):
            return configure.configure(json.dumps(config), path=self.path,
                                       validator=power.validate_config_data,
                                       service_action_fn=self.service)

    def test_validated_configuration_shared_between_service_and_writer(self):
        cfg = copy.deepcopy(DEFAULT)
        cfg['enabled'] = True
        cfg['ac_profile'] = 'performance'
        self.assertTrue(self.update(cfg))
        self.assertEqual(json.loads(self.path.read_text()), cfg)
        self.assertEqual(self.calls, [True])
        self.assertEqual(power.load_config(self.path), cfg)

    def test_disable_service_from_saved_configuration(self):
        cfg = copy.deepcopy(DEFAULT)
        cfg['enabled'] = False
        self.assertFalse(self.update(cfg))
        self.assertEqual(self.calls, [False])

    def test_invalid_config_never_changes_files_or_service(self):
        cfg = copy.deepcopy(DEFAULT)
        cfg['ac_profile'] = '../../arbitrary'
        original = self.path.read_bytes()
        with self.assertRaises(power.ConfigError):
            self.update(cfg)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.calls, [])

    def test_rollback_when_service_activation_fails(self):
        cfg = copy.deepcopy(DEFAULT)
        cfg['enabled'] = True
        original = self.path.read_bytes()

        def fail_service(enabled):
            raise RuntimeError('test systemd failure')

        with patch.object(configure, 'require_protected_directory'):
            with self.assertRaisesRegex(RuntimeError, 'systemd failure'):
                configure.configure(json.dumps(cfg), path=self.path,
                                   validator=power.validate_config_data,
                                   service_action_fn=fail_service)
        self.assertEqual(self.path.read_bytes(), original)

    def test_reject_unknown_fields(self):
        cfg = copy.deepcopy(DEFAULT)
        cfg['exec'] = 'shutdown now'
        with self.assertRaises(power.ConfigError):
            self.update(cfg)

    def test_size_limit(self):
        cfg = json.dumps(DEFAULT) + (' ' * 4097)
        with self.assertRaises(ValueError):
            with patch.object(configure, 'require_protected_directory'):
                configure.configure(cfg, path=self.path,
                                    validator=power.validate_config_data,
                                    service_action_fn=self.service)

    def test_helper_uses_same_schema_validator_as_daemon(self):
        validator = configure.load_validator(str(ROOT / 'overlay/usr/lib/iulinux/iulinux-power-automation'))
        self.assertEqual(validator(DEFAULT), DEFAULT)
        with self.assertRaises(ValueError):
            validator(dict(DEFAULT, version=99))

    def test_preserve_existing_configuration_on_invalid_json(self):
        original = self.path.read_bytes()
        with self.assertRaises(json.JSONDecodeError):
            with patch.object(configure, 'require_protected_directory'):
                configure.configure('{invalid', path=self.path,
                                    validator=power.validate_config_data,
                                    service_action_fn=self.service)
        self.assertEqual(self.path.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
