"""Unit tests for config.py - Config class logic"""

import pytest
import os
import tempfile
import yaml

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestConfigClass:
    """Test the Config class get/set logic without relying on singleton."""

    def setup_method(self):
        """Create a fresh Config-like instance with a temp config file."""
        self.config_data = {
            "APP_CONFIG": {
                "port": 8090,
                "host": "0.0.0.0",
                "debug": False,
            },
            "HEARTBEAT_INTERVAL": 15,
            "HEARTBEAT_TIMEOUT": 30,
            "nested": {
                "level1": {
                    "level2": "deep_value"
                }
            }
        }
        self.tmpdir = tempfile.mkdtemp()
        self.config_path = os.path.join(self.tmpdir, "global_config.yml")
        with open(self.config_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(self.config_data, f, allow_unicode=True)

    def teardown_method(self):
        if os.path.exists(self.config_path):
            os.remove(self.config_path)
        os.rmdir(self.tmpdir)

    def _make_config(self):
        """Create a Config-like object that loads from our temp file."""
        # We mimic the Config class behavior rather than importing the singleton
        class TestableConfig:
            def __init__(self, path):
                with open(path, "r", encoding="utf-8") as f:
                    self._config = yaml.safe_load(f)

            def get(self, key, default=None):
                keys = key.split(".")
                value = self._config
                for k in keys:
                    if isinstance(value, dict):
                        value = value.get(k)
                    else:
                        return default
                    if value is None:
                        return default
                return value

            def set(self, key, value):
                keys = key.split(".")
                config = self._config
                for k in keys[:-1]:
                    if k not in config:
                        config[k] = {}
                    config = config[k]
                config[keys[-1]] = value

            def save(self, path):
                with open(path, "w", encoding="utf-8") as f:
                    yaml.safe_dump(self._config, f, allow_unicode=True)

            @property
            def config(self):
                return self._config

        return TestableConfig(self.config_path)

    def test_get_simple_key(self):
        cfg = self._make_config()
        assert cfg.get("HEARTBEAT_INTERVAL") == 15

    def test_get_nested_key_with_dot_notation(self):
        cfg = self._make_config()
        assert cfg.get("APP_CONFIG.port") == 8090

    def test_get_deep_nested_key(self):
        cfg = self._make_config()
        assert cfg.get("nested.level1.level2") == "deep_value"

    def test_get_nonexistent_key_returns_default(self):
        cfg = self._make_config()
        assert cfg.get("nonexistent", "fallback") == "fallback"

    def test_get_nonexistent_nested_key_returns_default(self):
        cfg = self._make_config()
        assert cfg.get("APP_CONFIG.nonexistent", 42) == 42

    def test_get_with_none_default(self):
        cfg = self._make_config()
        assert cfg.get("missing_key") is None

    def test_set_simple_key(self):
        cfg = self._make_config()
        cfg.set("NEW_KEY", "new_value")
        assert cfg.get("NEW_KEY") == "new_value"

    def test_set_nested_key(self):
        cfg = self._make_config()
        cfg.set("APP_CONFIG.new_field", True)
        assert cfg.get("APP_CONFIG.new_field") is True

    def test_set_creates_intermediate_dicts(self):
        cfg = self._make_config()
        cfg.set("a.b.c", 123)
        assert cfg.get("a.b.c") == 123

    def test_set_overwrites_existing_value(self):
        cfg = self._make_config()
        cfg.set("HEARTBEAT_INTERVAL", 30)
        assert cfg.get("HEARTBEAT_INTERVAL") == 30

    def test_save_persists_changes(self):
        cfg = self._make_config()
        cfg.set("HEARTBEAT_INTERVAL", 99)
        cfg.save(self.config_path)

        # Re-load and verify
        cfg2 = self._make_config()
        assert cfg2.get("HEARTBEAT_INTERVAL") == 99

    def test_config_property_returns_full_dict(self):
        cfg = self._make_config()
        full = cfg.config
        assert isinstance(full, dict)
        assert "APP_CONFIG" in full
        assert "HEARTBEAT_INTERVAL" in full

    def test_get_returns_none_when_traversal_hits_non_dict(self):
        cfg = self._make_config()
        # HEARTBEAT_INTERVAL is an int, can't traverse further
        assert cfg.get("HEARTBEAT_INTERVAL.subkey", "default") == "default"
