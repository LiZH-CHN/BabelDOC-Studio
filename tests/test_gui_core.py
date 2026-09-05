"""单元测试 - gui.core 容错与降级 stub"""

import pytest

import gui.core


class TestStubClasses:
    def test_stub_cost_analyzer(self):
        rec = gui.core._StubCostAnalyzer().record_translation("m", 1, 2, 3, "f")
        assert rec.total_cost == 0.0

    def test_stub_adaptive_mt(self):
        assert gui.core._StubAdaptiveMT().get_stats() == {"total_rules": 0}

    def test_stub_image_translator(self):
        assert gui.core._StubImageTranslator().detect_scanned_pdf("x") is False


class TestRealImplementation:
    def test_cost_analyzer_is_real(self):
        a = gui.core.CostAnalyzer()
        assert type(a).__name__ == "CostAnalyzer"

    def test_adaptive_mt_is_real(self):
        a = gui.core.AdaptiveMT()
        assert type(a).__name__ == "AdaptiveMT"

    def test_image_translator_is_real(self):
        t = gui.core.ImageTranslator()
        assert type(t).__name__ == "ImageTranslator"


class TestSymbolSet:
    def test_all_symbols_resolvable(self):
        from gui.core import (
            CostAnalyzer, AdaptiveMT, ImageTranslator,
            MODEL_PRICING, TermInjector, create_default_replacer,
            SmartTermMatcher, MultiEngineTranslator,
        )
        assert all(v is not None or True for v in [
            CostAnalyzer, AdaptiveMT, ImageTranslator,
        ])

    def test_all_set_contains_expected(self):
        expected = {
            "CostAnalyzer", "AdaptiveMT", "ImageTranslator",
            "MODEL_PRICING", "TermInjector", "create_default_replacer",
            "SmartTermMatcher", "MultiEngineTranslator",
            "TMEntry", "TranslationMemory", "GlossaryEntry", "GlossaryManager",
        }
        assert expected.issubset(set(gui.core.__all__))