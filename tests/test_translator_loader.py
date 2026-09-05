"""单元测试 - translator_loader 延迟导入代理层"""

import builtins

import pytest

from gui.translator_loader import (
    DefaultTranslatorLoader,
    TranslatorImportError,
    TranslatorLoader,
    get_default_loader,
)


class TestTranslatorImportError:
    def test_str_contains_module(self):
        exc = TranslatorImportError("babeldoc.translator.model_limits", ValueError("x"))
        assert "babeldoc.translator.model_limits" in str(exc)

    def test_cause_preserved(self):
        original = ValueError("orig")
        exc = TranslatorImportError("foo", original)
        assert exc.__cause__ is original

    def test_is_runtime_error(self):
        exc = TranslatorImportError("foo", ValueError("x"))
        assert isinstance(exc, RuntimeError)


class TestDefaultTranslatorLoader:
    def test_load_returns_correct_symbols(self):
        loader = DefaultTranslatorLoader()
        cls = loader.load_openai_translator()
        assert cls.__name__ == "OpenAITranslator"
        cfg = loader.load_translation_config()
        assert cfg.__name__ == "TranslationConfig"
        atl = loader.load_async_translate()
        assert callable(atl)

    def test_cache_second_call_no_import(self):
        loader = DefaultTranslatorLoader()
        cls1 = loader.load_openai_translator()
        real_import = builtins.__import__

        import_count = [0]

        def counting_import(name, *args, **kwargs):
            if "babeldoc.translator.translator" in name:
                import_count[0] += 1
            return real_import(name, *args, **kwargs)

        builtins.__import__ = counting_import
        try:
            cls2 = loader.load_openai_translator()
        finally:
            builtins.__import__ = real_import
        assert import_count[0] == 0
        assert cls1 is cls2

    def test_missing_module_raises_import_error(self, monkeypatch):
        real_import = builtins.__import__

        def mock_import(name, *args, **kwargs):
            if name == "babeldoc.translator.translator":
                raise ModuleNotFoundError(
                    "No module named 'babeldoc.translator.model_limits'",
                    name="babeldoc.translator.model_limits",
                )
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", mock_import)

        loader = DefaultTranslatorLoader()
        with pytest.raises(TranslatorImportError) as exc_info:
            loader.load_openai_translator()
        assert "babeldoc.translator.model_limits" in str(exc_info.value)
        assert isinstance(exc_info.value.__cause__, ModuleNotFoundError)

    def test_resolve_missing_module_from_name_attr(self):
        exc = ModuleNotFoundError("msg", name="babeldoc.translator.model_limits")
        assert (
            DefaultTranslatorLoader._resolve_missing_module(exc)
            == "babeldoc.translator.model_limits"
        )

    def test_resolve_missing_module_from_message(self):
        exc = ModuleNotFoundError("No module named 'babeldoc.translator.foo'")
        result = DefaultTranslatorLoader._resolve_missing_module(exc)
        assert "babeldoc.translator.foo" in result


class TestGetDefaultLoader:
    def test_singleton(self):
        l1 = get_default_loader()
        l2 = get_default_loader()
        assert l1 is l2

    def test_returns_default_loader(self):
        loader = get_default_loader()
        assert isinstance(loader, DefaultTranslatorLoader)

    def test_protocol_compatible(self):
        loader = get_default_loader()
        assert isinstance(loader, TranslatorLoader)