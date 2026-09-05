"""豁免阶段识别接口与默认实现

实现 spec 5.1.1 规则3 豁免阶段规则：阶段标识+日志特征双策略识别
（design 策略3）。新增豁免阶段只需在 ExemptPhase 追加成员并在
ExemptPhaseRegistry 注册规则（spec 6.3.3 可扩展性）。
"""
from abc import ABC
from abc import abstractmethod

from gui.freeze_guard.exempt_phase_registry import ExemptPhaseRegistry
from gui.freeze_guard.freeze_diagnosis import ExemptPhase


class ExemptPhaseDetector(ABC):
    """豁免阶段识别器接口（design 2.2.2）。

    签名稳定，新增豁免阶段追加 ExemptPhase 成员并注册规则不视为破坏性变更。
    """

    @abstractmethod
    def on_stage(self, stage_value: str) -> None:
        """消费翻译阶段标识（TranslationStage value 或 babeldoc progress stage）。"""

    @abstractmethod
    def on_log(self, message: str) -> None:
        """消费日志消息，按特征关键词识别豁免阶段。"""

    @abstractmethod
    def is_exempt(self) -> bool:
        """当前是否处于任一豁免阶段。"""

    @abstractmethod
    def current_phase(self) -> ExemptPhase:
        """返回当前豁免阶段（NONE 表示非豁免）。"""


class DefaultExemptPhaseDetector(ExemptPhaseDetector):
    """默认豁免阶段识别器 - 双策略识别（design 策略3）。

    阶段标识匹配（LayoutParser/Parse PDF... -> PDF 解析）+
    日志特征匹配（load_onnx/DocLayoutModel/onnx -> ONNX 加载；
    cache/缓存/初始化 -> 缓存初始化）。

    日志源优先于阶段源：当日志命中豁免时以日志判定为准（更具体），
    日志未命中时回落到阶段判定。每条日志重置日志源判定，确保
    豁免阶段随日志内容实时变化（ONNX 加载完成后的普通日志即清除豁免）。
    """

    def __init__(self, registry: ExemptPhaseRegistry) -> None:
        self._registry = registry
        self._stage_phase: ExemptPhase = ExemptPhase.NONE
        self._log_phase: ExemptPhase = ExemptPhase.NONE

    def on_stage(self, stage_value: str) -> None:
        matched = self._registry.match_stage(stage_value)
        self._stage_phase = matched if matched is not None else ExemptPhase.NONE

    def on_log(self, message: str) -> None:
        matched = self._registry.match_log(message)
        self._log_phase = matched if matched is not None else ExemptPhase.NONE

    def is_exempt(self) -> bool:
        return self.current_phase() is not ExemptPhase.NONE

    def current_phase(self) -> ExemptPhase:
        if self._log_phase is not ExemptPhase.NONE:
            return self._log_phase
        return self._stage_phase

    def reset(self) -> None:
        """重置识别状态以备下次翻译。"""
        self._stage_phase = ExemptPhase.NONE
        self._log_phase = ExemptPhase.NONE