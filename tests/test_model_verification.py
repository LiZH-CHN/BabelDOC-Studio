"""单元测试 - 模型可用性验证错误分类"""

import openai
import pytest

from gui.main_window import ModelAvailabilityChecker, ModelVerifyResult
from gui.translator_loader import TranslatorLoader


def _make_exception(cls):
    """构造一个指定类型的异常实例，不依赖具体构造参数。"""
    exc = cls.__new__(cls)
    exc.args = ("fake error",)
    return exc


class _RaisingLoader(TranslatorLoader):
    """测试用 Loader，实例化时直接抛出指定异常。"""

    def __init__(self, exc):
        self._exc = exc

    def load_openai_translator(self):
        raise self._exc

    def load_translation_config(self):
        raise self._exc

    def load_async_translate(self):
        raise self._exc


class TestModelAvailabilityChecker:
    """测试模型验证器对不同类型错误的分类"""

    @pytest.mark.parametrize(
        "exc_cls,expected_category",
        [
            (openai.AuthenticationError, "auth"),
            (openai.APIConnectionError, "network"),
            (openai.APIStatusError, "service"),
            (RuntimeError, "other"),
        ],
    )
    def test_error_categories(self, exc_cls, expected_category):
        exc = _make_exception(exc_cls)
        loader = _RaisingLoader(exc)
        checker = ModelAvailabilityChecker("fake-key", loader=loader)
        result = checker.verify_model("deepseek-chat", "https://api.deepseek.com/v1")
        assert isinstance(result, ModelVerifyResult)
        assert result.is_available is False
        assert result.error_category == expected_category
