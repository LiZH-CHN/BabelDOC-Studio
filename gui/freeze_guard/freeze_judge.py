"""冻结判定协调器

实现 spec 5.1 核心能力冻结判定准确性，编排 豁免->(间隙超阈值 且 后台活跃)
->产出诊断（design 策略1-2、2.2.2）。
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from gui.freeze_guard.freeze_diagnosis import FreezeConfig
from gui.freeze_guard.freeze_diagnosis import FreezeJudgeContext
from gui.freeze_guard.freeze_diagnosis import FreezeJudgeDiagnosis
from gui.freeze_guard.freeze_diagnosis import FreezeVerdict

if TYPE_CHECKING:
    from gui.fault_tolerance import HeartbeatWatchdog
    from gui.freeze_guard.backend_activity import BackendActivityWindow
    from gui.freeze_guard.exempt_phase import ExemptPhaseDetector


class FreezeJudge:
    """冻结判定协调器（design 2.1.2 模块4、2.2.2）。

    编排顺序：先查豁免->再查（间隙超阈值 且 后台活跃）->产出诊断。
    职责分离：仅产出判定，不触发安全停止（由 MainWindow 据诊断决策）。
    """

    def __init__(
        self,
        watchdog: HeartbeatWatchdog,
        activity_window: BackendActivityWindow,
        exempt_detector: ExemptPhaseDetector,
        config: FreezeConfig,
    ) -> None:
        self._watchdog = watchdog
        self._activity_window = activity_window
        self._exempt_detector = exempt_detector
        self._config = config

    def judge(self, context: FreezeJudgeContext) -> FreezeJudgeDiagnosis:
        """编排冻结判定，产出诊断（spec 5.1.1 规则3-4/5、5.1.2 交互流程）。

        豁免阶段直接产出 EXEMPTED（跳过冻结判定，spec 5.1.1 规则3）；
        非豁免则 间隙>阈值 且 后台活跃 产出 FROZEN，否则 NOT_FROZEN。
        """
        exempt = self._exempt_detector.is_exempt()
        current_phase = self._exempt_detector.current_phase()
        elapsed = self._watchdog.progress_elapsed()
        active = self._activity_window.is_active()

        if exempt:
            verdict = FreezeVerdict.EXEMPTED
        elif elapsed > self._config.freeze_threshold_s and active:
            verdict = FreezeVerdict.FROZEN
        else:
            verdict = FreezeVerdict.NOT_FROZEN

        return FreezeJudgeDiagnosis(
            progress_elapsed_s=elapsed,
            backend_active=active,
            current_phase=current_phase,
            exempt=exempt,
            verdict=verdict,
        )