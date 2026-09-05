"""冻结误报修正组件子包（spec freeze_false_pos）。

承载冻结判定准确性、安全停止的事件循环保护、冻结监测可观测性与诊断三大能力。
"""
from gui.freeze_guard.backend_activity import BackendActivityWindow
from gui.freeze_guard.exempt_phase import DefaultExemptPhaseDetector
from gui.freeze_guard.exempt_phase import ExemptPhaseDetector
from gui.freeze_guard.exempt_phase_registry import ExemptPhaseRegistry
from gui.freeze_guard.freeze_diagnosis import ExemptPhase
from gui.freeze_guard.freeze_diagnosis import FreezeConfig
from gui.freeze_guard.freeze_diagnosis import FreezeJudgeContext
from gui.freeze_guard.freeze_diagnosis import FreezeJudgeDiagnosis
from gui.freeze_guard.freeze_diagnosis import FreezeVerdict
from gui.freeze_guard.freeze_judge import FreezeJudge
from gui.freeze_guard.safe_stop_guard import EventLoopSafeStopper
from gui.freeze_guard.threshold_validator import ThresholdValidator

__all__ = [
    "ExemptPhase",
    "FreezeVerdict",
    "FreezeConfig",
    "FreezeJudgeContext",
    "FreezeJudgeDiagnosis",
    "BackendActivityWindow",
    "ExemptPhaseDetector",
    "DefaultExemptPhaseDetector",
    "ExemptPhaseRegistry",
    "ThresholdValidator",
    "EventLoopSafeStopper",
    "FreezeJudge",
]