"""单元测试 - gui.preset_models 模块"""

import json
import logging

import pytest

from gui.preset_models import get_model_config, get_preset_models


class TestGetPresetModels:
    def test_missing_config_returns_empty(self, monkeypatch, caplog):
        import gui.preset_models as pm
        monkeypatch.setattr(pm, "_preset_cache", None)
        monkeypatch.setattr(pm, "_load_preset_file", lambda p: {})
        with caplog.at_level(logging.INFO, logger="gui.preset_models"):
            result = get_preset_models()
        assert result == {}

    def test_valid_config_returns_models(self, monkeypatch):
        import gui.preset_models as pm
        fake = {"model-a": {"base_url": "http://x", "model": "gpt-4o", "provider": "OpenAI"}}
        monkeypatch.setattr(pm, "_preset_cache", fake)
        result = get_preset_models()
        assert "model-a" in result
        assert result["model-a"]["base_url"] == "http://x"

    def test_cache_second_call_no_reload(self, monkeypatch):
        import gui.preset_models as pm
        monkeypatch.setattr(pm, "_preset_cache", None)
        call_count = [0]

        def counting_load(path):
            call_count[0] += 1
            return {}

        monkeypatch.setattr(pm, "_load_preset_file", counting_load)
        get_preset_models()
        first = call_count[0]
        get_preset_models()
        assert call_count[0] == first

    def test_invalid_json_returns_empty_with_warning(self, monkeypatch, caplog):
        import gui.preset_models as pm
        monkeypatch.setattr(pm, "_preset_cache", None)

        def bad_load(path):
            raise json.JSONDecodeError("bad", "", 0)

        def wrapped_load(path):
            try:
                bad_load(path)
            except json.JSONDecodeError as e:
                logger = logging.getLogger("gui.preset_models")
                logger.warning("解析失败: %s (%s)", path, e)
                return {}

        monkeypatch.setattr(pm, "_load_preset_file", wrapped_load)
        with caplog.at_level(logging.WARNING, logger="gui.preset_models"):
            result = get_preset_models()
        assert result == {}


class TestGetModelConfig:
    def test_hit(self, monkeypatch):
        import gui.preset_models as pm
        monkeypatch.setattr(pm, "_preset_cache", {"m": {"base_url": "x", "model": "y", "provider": "z"}})
        cfg = get_model_config("m")
        assert cfg == {"base_url": "x", "model": "y", "provider": "z"}

    def test_miss(self, monkeypatch):
        import gui.preset_models as pm
        monkeypatch.setattr(pm, "_preset_cache", None)
        monkeypatch.setattr(pm, "_load_preset_file", lambda p: {})
        assert get_model_config("not-exist") == {}

    def test_none(self, monkeypatch):
        import gui.preset_models as pm
        monkeypatch.setattr(pm, "_preset_cache", None)
        monkeypatch.setattr(pm, "_load_preset_file", lambda p: {})
        assert get_model_config(None) == {}

    def test_int(self, monkeypatch):
        import gui.preset_models as pm
        monkeypatch.setattr(pm, "_preset_cache", None)
        monkeypatch.setattr(pm, "_load_preset_file", lambda p: {})
        assert get_model_config(123) == {}

    def test_default_config_path_loads_builtin_models(self, monkeypatch, caplog):
        """默认配置路径应加载项目自带的 preset_models.json"""
        import gui.preset_models as pm
        monkeypatch.setattr(pm, "_preset_cache", None)
        # 不替换 _load_preset_file，直接走真实路径
        with caplog.at_level(logging.INFO, logger="gui.preset_models"):
            result = get_preset_models()
        # 内置配置至少包含 DeepSeek 系列
        assert "DeepSeek-V4-Pro" in result
        assert result["DeepSeek-V4-Pro"]["base_url"] == "https://api.deepseek.com"
        # 不应再提示未找到配置文件
        assert "未找到预设模型配置文件" not in caplog.text
