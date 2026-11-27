"""
翻译质量与记忆模块
包含：翻译记忆库、术语库、QA 检查、质量评分、术语替换、高级翻译功能
"""
import logging

logger = logging.getLogger(__name__)


# ============================================================
# 降级 stub 类（子模块导入失败时兜底）
# ============================================================

class _StubCostRecord:
    """CostRecord 降级 stub。"""

    @property
    def total_cost(self) -> float:
        return 0.0


class _StubCostAnalyzer:
    """CostAnalyzer 降级 stub。"""

    def record_translation(
        self, model, prompt_tokens, completion_tokens, cached_tokens, file_name
    ):
        return _StubCostRecord()


class _StubAdaptiveMT:
    """AdaptiveMT 降级 stub。"""

    def get_stats(self) -> dict:
        return {"total_rules": 0}


class _StubImageTranslator:
    """ImageTranslator 降级 stub。"""

    def detect_scanned_pdf(self, pdf_path: str) -> bool:
        return False


# ============================================================
# 聚合导入（容错：某子模块失败不阻断整个包）
# ============================================================

try:
    from gui.core.translation_memory import TMEntry
    from gui.core.translation_memory import TranslationMemory
except (ImportError, ModuleNotFoundError, SyntaxError) as e:
    logger.warning("gui.core 子模块导入失败: translation_memory: %s", e)
    TMEntry = type("TMEntry", (), {})
    TranslationMemory = type("TranslationMemory", (), {})

try:
    from gui.core.glossary_manager import GlossaryEntry
    from gui.core.glossary_manager import GlossaryManager
except (ImportError, ModuleNotFoundError, SyntaxError) as e:
    logger.warning("gui.core 子模块导入失败: glossary_manager: %s", e)
    GlossaryEntry = type("GlossaryEntry", (), {})
    GlossaryManager = type("GlossaryManager", (), {})

try:
    from gui.core.term_replacer import SmartTermMatcher
    from gui.core.term_replacer import TermInjector
    from gui.core.term_replacer import TermReplacer
    from gui.core.term_replacer import create_default_replacer
except (ImportError, ModuleNotFoundError, SyntaxError) as e:
    logger.warning("gui.core 子模块导入失败: term_replacer: %s", e)
    TermReplacer = type("TermReplacer", (), {})
    TermInjector = None
    SmartTermMatcher = None
    create_default_replacer = None

try:
    from gui.core.ai_glossary import AI_CS_GLOSSARY
    from gui.core.ai_glossary import get_all_terms
    from gui.core.ai_glossary import get_domains
    from gui.core.ai_glossary import get_sub_domains
    from gui.core.ai_glossary import get_terms_by_domain
except (ImportError, ModuleNotFoundError, SyntaxError) as e:
    logger.warning("gui.core 子模块导入失败: ai_glossary: %s", e)
    AI_CS_GLOSSARY = {}
    get_all_terms = lambda: {}
    get_terms_by_domain = lambda domain: []
    get_domains = lambda: []
    get_sub_domains = lambda: []

try:
    from gui.core.domain_detector import detect_domain
    from gui.core.domain_detector import get_all_domains
    from gui.core.domain_detector import get_best_domain
except (ImportError, ModuleNotFoundError, SyntaxError) as e:
    logger.warning("gui.core 子模块导入失败: domain_detector: %s", e)
    detect_domain = lambda text: ""
    get_best_domain = lambda text: ""
    get_all_domains = lambda: []

try:
    from gui.core.advanced_translation import DEFAULT_PRICING
    from gui.core.advanced_translation import MODEL_PRICING
    from gui.core.advanced_translation import AdaptiveMT
    from gui.core.advanced_translation import CostAnalyzer
    from gui.core.advanced_translation import CostRecord
    from gui.core.advanced_translation import CostSummary
    from gui.core.advanced_translation import FeedbackEntry
    from gui.core.advanced_translation import ImageTranslator
    from gui.core.advanced_translation import MultiEngineTranslator
    from gui.core.advanced_translation import OCRResult
    from gui.core.advanced_translation import TranslationCandidate
except (ImportError, ModuleNotFoundError, SyntaxError) as e:
    logger.warning("gui.core 子模块导入失败: advanced_translation: %s", e)
    CostAnalyzer = _StubCostAnalyzer
    CostRecord = _StubCostRecord
    CostSummary = type("CostSummary", (), {})
    MultiEngineTranslator = None
    TranslationCandidate = type("TranslationCandidate", (), {})
    AdaptiveMT = _StubAdaptiveMT
    FeedbackEntry = type("FeedbackEntry", (), {})
    ImageTranslator = _StubImageTranslator
    OCRResult = type("OCRResult", (), {})
    MODEL_PRICING = {}
    DEFAULT_PRICING = {}


__all__ = [
    "TMEntry",
    "TranslationMemory",
    "GlossaryEntry",
    "GlossaryManager",
    "TermReplacer",
    "TermInjector",
    "SmartTermMatcher",
    "create_default_replacer",
    "AI_CS_GLOSSARY",
    "get_all_terms",
    "get_terms_by_domain",
    "get_domains",
    "get_sub_domains",
    "detect_domain",
    "get_best_domain",
    "get_all_domains",
    "CostAnalyzer",
    "CostRecord",
    "CostSummary",
    "MultiEngineTranslator",
    "TranslationCandidate",
    "AdaptiveMT",
    "FeedbackEntry",
    "ImageTranslator",
    "OCRResult",
    "MODEL_PRICING",
    "DEFAULT_PRICING",
]
