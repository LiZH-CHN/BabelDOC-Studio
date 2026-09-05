"""单元测试 - il_translator_llm_only.py 的 JSON 解析与参考文献跳过"""

import dataclasses
import inspect

import pytest
from babeldoc.format.pdf.document_il.midend.il_translator_llm_only import (
    BatchParagraph,
)
from babeldoc.format.pdf.document_il.midend.il_translator_llm_only import (
    ILTranslatorLLMOnly,
)
from babeldoc.format.pdf.translation_config import TranslationConfig
from gui.translator_backend import TranslationOptions
from gui.translator_backend import TranslationPipeline
from gui.translation_worker import TranslationWorker


class TestIlTranslatorRobustJsonDecode:
    """测试 il_translator 的 _robust_json_decode"""

    def test_parse_concatenated_objects_with_skip(self):
        """解析跳过非 JSON 文本的 {obj1}{obj2}"""
        text = '''Prompt analysis text...
Let me output:
{"id": 0, "output": "你好", "input": "hello"}{"id": 1, "output": "世界", "input": "world"}'''
        result = ILTranslatorLLMOnly._robust_json_decode(text)
        assert result is not None
        assert len(result) >= 2

    def test_parse_standard_array(self):
        text = '[{"id": 0, "output": "你好"}, {"id": 1, "output": "世界"}]'
        result = ILTranslatorLLMOnly._robust_json_decode(text)
        assert isinstance(result, list)
        assert len(result) == 2

    def test_parse_single_object(self):
        text = '{"id": 0, "output": "你好"}'
        result = ILTranslatorLLMOnly._robust_json_decode(text)
        assert isinstance(result, list)
        assert len(result) == 1

    def test_no_valid_json(self):
        text = "This has no JSON at all"
        result = ILTranslatorLLMOnly._robust_json_decode(text)
        assert result is None


class TestIlTranslatorCleanJsonOutput:
    """测试 il_translator 的 _clean_json_output"""

    def test_strip_markdown(self):
        output = '```json\n[{"id": 0, "output": "test"}]\n```'
        result = ILTranslatorLLMOnly._clean_json_output(output)
        assert not result.startswith("```")

    def test_strip_prefix_text(self):
        """从自然语言前缀中提取 JSON"""
        output = 'Chain of thought analysis...\nHere is the result:\n[{"id": 0, "output": "test"}]'
        result = ILTranslatorLLMOnly._clean_json_output(output)
        assert result.startswith("[")


# ---------------------------------------------------------------------------
# 参考文献跳过场景守护测试（R2/R3/R4，spec 决策 1/2/3）
# 测试桩原则：不真实构造 TranslationConfig / 翻译引擎，不启动 Qt 事件循环
# ---------------------------------------------------------------------------


class _StubComposition:
    """未知类型 composition：CID/placeholder 检查均安全返回 False"""

    pdf_line = None
    pdf_same_style_characters = None
    pdf_same_style_unicode_characters = None
    pdf_formula = None
    pdf_character = None


class _StubParagraph:
    def __init__(self, unicode_text, layout_label="text"):
        self.unicode = unicode_text
        self.layout_label = layout_label
        self.debug_id = 0
        self.pdf_paragraph_composition = [_StubComposition()]


class _BoomText:
    """strip() 抛异常的文本替身：触发检测期异常但不影响 debug_id/unicode 判空"""

    def strip(self):
        raise RuntimeError("boom")


class _StubPage:
    def __init__(self, paragraphs):
        self.pdf_paragraph = paragraphs
        self.pdf_font = []
        self.pdf_xobject = []


class _StubDocument:
    def __init__(self, pages):
        self.page = pages


class _StubPbar:
    def __init__(self):
        self.advanced = 0

    def advance(self, n=1):
        self.advanced += n

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class _StubProgressMonitor:
    def stage_start(self, name, total):
        return _StubPbar()


class _StubSharedContext:
    def __init__(self):
        self.first_paragraph = None
        self.recent_title_paragraph = None

    def snapshot_title_paragraph(self, paragraph):
        return paragraph

    def get_glossaries_for_translation(self, auto_extract):
        return []


class _StubConfig:
    def __init__(self, skip_references=True):
        self.skip_references = skip_references
        self.min_text_length = 5
        self.pool_max_workers = 1
        self.debug = False
        self.working_dir = None
        self.progress_monitor = _StubProgressMonitor()
        self.shared_context_cross_split_part = _StubSharedContext()

    def get_working_file_path(self, name):
        return name

    def raise_if_cancelled(self):
        return None


class _StubTracker:
    def new_paragraph(self):
        return None

    def new_page(self):
        return self


class _StubExecutor:
    def __init__(self):
        self.submitted = []

    def submit(self, fn, *args, **kwargs):
        self.submitted.append((fn, args, kwargs))


class _StubILTranslator:
    def __init__(self):
        self.docs = None


def _make_translator(config):
    """绕过 __init__ 构造轻量实例（不触发引擎/tokenizer/glossary 初始化）"""
    instance = ILTranslatorLLMOnly.__new__(ILTranslatorLLMOnly)
    instance.translation_config = config
    instance.il_translator = _StubILTranslator()
    instance.shared_context_cross_split_part = (
        config.shared_context_cross_split_part
    )
    instance.total_count = 0
    instance.ok_count = 0
    instance.fallback_count = 0
    return instance


def _run_translate(monkeypatch, instance, docs):
    """执行 translate() 并隔离三个 process_* 子流程（记录调用）"""
    calls = []
    monkeypatch.setattr(
        instance,
        "process_cross_page_paragraph",
        lambda *a, **k: calls.append("cross_page"),
    )
    monkeypatch.setattr(
        instance,
        "process_cross_column_paragraph",
        lambda *a, **k: calls.append("cross_column"),
    )
    monkeypatch.setattr(
        instance, "process_page", lambda *a, **k: calls.append("page")
    )
    instance.translate(docs)
    return calls


def _collect_batched_paragraphs(executor):
    batched = []
    for fn, args, _kwargs in executor.submitted:
        if args and isinstance(args[0], BatchParagraph):
            batched.extend(args[0].paragraphs)
    return batched


class TestILTranslatorLLMOnlyReferenceSkip:
    """参考文献跳过端到端场景守护（含具名守护 test_body_paragraph_not_filtered）"""

    def test_body_paragraph_not_filtered(self, monkeypatch):
        """R3 核心禁止项：边界前正文段落不被过滤，仅边界后条目被跳过"""
        config = _StubConfig(skip_references=True)
        instance = _make_translator(config)
        body1 = _StubParagraph("This is the first body paragraph.")
        body2 = _StubParagraph("The model [1] performs well in benchmarks.")
        title = _StubParagraph("References", layout_label="title")
        ref1 = _StubParagraph("Smith, J. (2020). Deep learning systems.")
        ref2 = _StubParagraph("Doe, A. (2021). Another related study.")
        docs = _StubDocument(
            [_StubPage([body1, body2, title, ref1]), _StubPage([ref2])]
        )

        _run_translate(monkeypatch, instance, docs)

        boundary = instance._reference_paragraph_ids
        assert id(body1) not in boundary
        assert id(body2) not in boundary
        assert id(ref1) in boundary
        assert id(ref2) in boundary

        assert instance._should_translate_paragraph(body1) is True
        assert instance._should_translate_paragraph(body2) is True
        assert instance._should_translate_paragraph(ref1) is False
        assert instance._should_translate_paragraph(ref2) is False

        # 主路径：条目不进入翻译批次，正文被收集进批次
        executor = _StubExecutor()
        pbar = _StubPbar()
        ILTranslatorLLMOnly.process_page(
            instance, docs.page[0], executor, pbar, _StubTracker(), None, set()
        )
        batched_ids = {id(p) for p in _collect_batched_paragraphs(executor)}
        assert id(body1) in batched_ids
        assert id(body2) in batched_ids
        assert id(ref1) not in batched_ids
        # 条目跳过时同步推进进度条（仅 ref1 一条）
        assert pbar.advanced == 1

    def test_inline_citation_in_body_translated(self, monkeypatch):
        """口径验证：边界前正文含行内引用标记仍被翻译（仅文末列表被识别）"""
        config = _StubConfig(skip_references=True)
        instance = _make_translator(config)
        body = _StubParagraph(
            "Deep learning [1] improves results (et al., 2023) greatly."
        )
        docs = _StubDocument([_StubPage([body])])
        _run_translate(monkeypatch, instance, docs)

        assert instance._reference_paragraph_ids == set()
        assert instance._is_reference_entry(body) is False
        assert instance._should_translate_paragraph(body) is True

    def test_reference_entries_skipped(self, monkeypatch):
        """R3：边界后多条条目（含跨页延续条目）逐段判定为跳过、不进入翻译批次"""
        config = _StubConfig(skip_references=True)
        instance = _make_translator(config)
        body = _StubParagraph("Body text before references section.")
        title = _StubParagraph("参考文献")
        ref1 = _StubParagraph("王五. (2022). 第一篇论文标题.")
        ref2 = _StubParagraph("赵六. (2023). 第二篇论文标题.")
        docs = _StubDocument(
            [_StubPage([body, title, ref1]), _StubPage([ref2])]
        )
        _run_translate(monkeypatch, instance, docs)

        boundary = instance._reference_paragraph_ids
        assert id(ref1) in boundary
        assert id(ref2) in boundary
        assert instance._is_reference_entry(ref1) is True
        assert instance._is_reference_entry(ref2) is True
        assert instance._is_reference_entry(body) is False

        for page in docs.page:
            executor = _StubExecutor()
            ILTranslatorLLMOnly.process_page(
                instance, page, executor, _StubPbar(), _StubTracker(), None, set()
            )
            batched_ids = {
                id(p) for p in _collect_batched_paragraphs(executor)
            }
            assert id(ref1) not in batched_ids
            assert id(ref2) not in batched_ids

    def test_switch_off_translates_all(self, monkeypatch):
        """R4：开关关闭时不执行边界检测，全部段落判定为翻译"""
        config = _StubConfig(skip_references=False)
        instance = _make_translator(config)
        title = _StubParagraph("References", layout_label="title")
        ref = _StubParagraph("Smith, J. (2020). Deep learning systems.")
        docs = _StubDocument([_StubPage([title, ref])])
        detect_calls = []
        monkeypatch.setattr(
            instance,
            "_detect_reference_boundary",
            lambda d: detect_calls.append(d) or set(),
        )
        _run_translate(monkeypatch, instance, docs)

        assert detect_calls == []
        assert instance._reference_paragraph_ids == set()
        assert instance._should_translate_paragraph(title) is True
        assert instance._should_translate_paragraph(ref) is True

    def test_detection_exception_degrades_to_translate_all(self, monkeypatch):
        """R4：检测期异常被吞、边界集合为空、translate() 主流程不抛异常"""
        config = _StubConfig(skip_references=True)
        instance = _make_translator(config)
        bad = _StubParagraph(_BoomText())
        docs = _StubDocument([_StubPage([bad])])
        # 不抛异常（含 total 计数与边界检测全流程）
        _run_translate(monkeypatch, instance, docs)

        assert instance._reference_paragraph_ids == set()
        assert instance._is_reference_entry(bad) is False

    def test_config_passthrough_to_core(self):
        """R2：skip_references 链路传递断言（纯数据断言，import 即测）"""
        # TranslationConfig.__init__ 参数列表末尾存在 skip_references，默认 True
        params = list(inspect.signature(TranslationConfig.__init__).parameters.values())
        assert params[-1].name == "skip_references"
        assert params[-1].default is True

        # TranslationOptions 字段默认 True
        fields = {f.name: f for f in dataclasses.fields(TranslationOptions)}
        assert "skip_references" in fields
        assert fields["skip_references"].default is True

        # _config_to_options 映射：显式 False 传递；缺键回退 True
        worker = TranslationWorker.__new__(TranslationWorker)
        options = worker._config_to_options({"skip_references": False})
        assert options.skip_references is False
        assert worker._config_to_options({}).skip_references is True

        # run_async 构造 TranslationConfig 时传递该字段
        source = inspect.getsource(TranslationPipeline.run_async)
        assert "skip_references=self.options.skip_references" in source