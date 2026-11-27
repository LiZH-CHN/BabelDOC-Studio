"""翻译器延迟导入代理层。

隔离 GUI 对 babeldoc.translator.translator 的导入期强依赖，
将导入推迟到翻译触发期，确保模块缺失时 GUI 仍能启动。
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any
from typing import Protocol
from typing import runtime_checkable

logger = logging.getLogger(__name__)


class TranslatorImportError(RuntimeError):
    """翻译器模块导入失败异常。

    将 ImportError/ModuleNotFoundError/SyntaxError 转换为面向用户的可定位错误。
    """

    def __init__(self, missing_module: str, original: BaseException) -> None:
        self.missing_module = missing_module
        self.__cause__ = original
        super().__init__(str(self))

    def __str__(self) -> str:
        return f"翻译器模块缺失：{self.missing_module}"


@runtime_checkable
class TranslatorLoader(Protocol):
    """翻译器延迟加载接口。

    隔离 GUI 对 babeldoc.translator.translator 的导入期强依赖，
    将导入推迟到翻译触发期。
    """

    def load_openai_translator(self) -> type:
        """加载 OpenAITranslator 类。"""
        ...

    def load_translation_config(self) -> type:
        """加载 TranslationConfig 类。"""
        ...

    def load_async_translate(self) -> Callable[..., Any]:
        """加载 async_translate 协程函数。"""
        ...


class DefaultTranslatorLoader:
    """默认翻译器延迟加载实现。

    首次调用各 load_* 方法时执行真实导入并缓存，
    后续调用 O(1) 返回缓存。导入失败时抛出 TranslatorImportError。
    """

    __slots__ = ("_translator_cls", "_config_cls", "_async_translate")

    def __init__(self) -> None:
        self._translator_cls: type | None = None
        self._config_cls: type | None = None
        self._async_translate: Callable[..., Any] | None = None

    @staticmethod
    def _resolve_missing_module(original: BaseException) -> str:
        """从原始异常解析缺失模块名。"""
        name = getattr(original, "name", None)
        if name:
            return name
        msg = str(original)
        lowered = msg.lower()
        for prefix in ("no module named", "no module"):
            pos = lowered.find(prefix)
            if pos != -1:
                tail = msg[pos + len(prefix):].strip().strip("'\"")
                if tail:
                    return tail
        return "babeldoc.translator.translator"

    def load_openai_translator(self) -> type:
        if self._translator_cls is not None:
            return self._translator_cls
        try:
            from babeldoc.translator.translator import OpenAITranslator
        except (ImportError, ModuleNotFoundError, SyntaxError) as exc:
            missing = self._resolve_missing_module(exc)
            logger.warning("OpenAITranslator 导入失败: %s", exc)
            raise TranslatorImportError(missing, exc) from exc
        self._translator_cls = OpenAITranslator
        return OpenAITranslator

    def load_translation_config(self) -> type:
        if self._config_cls is not None:
            return self._config_cls
        try:
            from babeldoc.format.pdf.translation_config import TranslationConfig
        except (ImportError, ModuleNotFoundError, SyntaxError) as exc:
            missing = self._resolve_missing_module(exc)
            logger.warning("TranslationConfig 导入失败: %s", exc)
            raise TranslatorImportError(missing, exc) from exc
        self._config_cls = TranslationConfig
        return TranslationConfig

    def load_async_translate(self) -> Callable[..., Any]:
        if self._async_translate is not None:
            return self._async_translate
        try:
            from babeldoc.format.pdf.high_level import async_translate
        except (ImportError, ModuleNotFoundError, SyntaxError) as exc:
            missing = self._resolve_missing_module(exc)
            logger.warning("async_translate 导入失败: %s", exc)
            raise TranslatorImportError(missing, exc) from exc
        self._async_translate = async_translate
        return async_translate


_default_loader: DefaultTranslatorLoader | None = None


def get_default_loader() -> TranslatorLoader:
    """返回进程内唯一的 DefaultTranslatorLoader 单例（惰性实例化）。"""
    global _default_loader
    if _default_loader is None:
        _default_loader = DefaultTranslatorLoader()
    return _default_loader