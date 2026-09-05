"""可扩展豁免规则注册表

维护"阶段标识/日志特征关键词 -> ExemptPhase"的可扩展规则集合
（spec 6.3.3 可扩展性、design 2.1.2 模块2）。
"""
from gui.freeze_guard.freeze_diagnosis import ExemptPhase


class ExemptPhaseRegistry:
    """豁免阶段识别规则注册表（spec 6.3.3 可扩展性）。

    新增豁免阶段只需在 ExemptPhase 追加成员并在此注册识别规则，
    FreezeJudge 主干不感知具体阶段。
    """

    def __init__(self) -> None:
        self._stage_rules: dict[str, ExemptPhase] = {}
        self._log_keyword_rules: dict[str, ExemptPhase] = {}

    def register_stage(self, stage_value: str, phase: ExemptPhase) -> None:
        """注册阶段标识识别规则（spec 6.3.2 判定依据）。"""
        self._stage_rules[stage_value] = phase

    def register_log_keyword(self, keyword: str, phase: ExemptPhase) -> None:
        """注册日志特征关键词识别规则（spec 6.3.2 判定依据）。"""
        self._log_keyword_rules[keyword] = phase

    def match_stage(self, stage_value: str) -> ExemptPhase | None:
        """查询阶段标识是否命中豁免规则（纯查询无副作用，spec 6.3.2）。"""
        return self._stage_rules.get(stage_value)

    def match_log(self, message: str) -> ExemptPhase | None:
        """查询日志消息是否命中豁免特征关键词（纯查询无副作用，spec 6.3.2）。

        大小写不敏感匹配，命中多个关键词时返回首个匹配。
        """
        if not message:
            return None
        lowered = message.lower()
        for keyword, phase in self._log_keyword_rules.items():
            if keyword.lower() in lowered:
                return phase
        return None

    @classmethod
    def create_default(cls) -> "ExemptPhaseRegistry":
        """装配默认豁免规则集合（design 策略3 三阶段）。

        - ONNX 加载：日志特征匹配（load_onnx/DocLayoutModel/布局模型/onnx）
        - PDF 布局解析：babeldoc progress stage 字段（LayoutParser/Parse PDF...）
        - 缓存初始化：日志特征匹配（cache/缓存/初始化）
        """
        registry = cls()
        for stage_value in (
            "LayoutParser",
            "Parse PDF and Create Intermediate Representation",
            "Parse PDF",
        ):
            registry.register_stage(stage_value, ExemptPhase.PDF_LAYOUT_PARSING)
        for keyword in (
            "load_onnx",
            "doconlayoutmodel",
            "doclayoutmodel",
            "布局模型",
            "onnx",
        ):
            registry.register_log_keyword(keyword, ExemptPhase.ONNX_LOADING)
        for keyword in ("cache", "缓存", "初始化"):
            registry.register_log_keyword(keyword, ExemptPhase.CACHE_INITIALIZING)
        return registry