"""冻结判定数据模型与契约层

定义冻结判定全部组件共享的不可变数据载体（spec 5.3、6.1-6.4、design 2.3.2）。
"""
from dataclasses import dataclass
from enum import Enum


class ExemptPhase(Enum):
    """豁免阶段分类码（spec 6.3.1）。

    覆盖已知长耗时同步初始化阶段，新增阶段只需追加成员并在
    ExemptPhaseRegistry 注册识别规则（spec 6.3.3 可扩展性）。
    """
    NONE = "none"
    ONNX_LOADING = "onnx_loading"
    PDF_LAYOUT_PARSING = "pdf_layout_parsing"
    CACHE_INITIALIZING = "cache_initializing"


class FreezeVerdict(Enum):
    """冻结判定结果分类码（spec 5.1.1 规则3-4）。"""
    NOT_FROZEN = "not_frozen"
    EXEMPTED = "exempted"
    FROZEN = "frozen"


@dataclass(frozen=True)
class FreezeConfig:
    """冻结监测配置 - 全部为可观测常量（spec 6.1/6.2、design 2.1.2）。

    默认值满足 freeze_threshold_s > check_interval_s 约束（60.0 > 30.0），
    非法由 ThresholdValidator 启动期强制（spec 5.1.1 规则4）。
    """
    freeze_threshold_s: float = 60.0
    check_interval_s: float = 30.0
    activity_window_s: float = 5.0
    cancel_converge_step_s: float = 0.1


@dataclass(frozen=True)
class FreezeJudgeContext:
    """冻结判定入参 DTO（design 2.3.2）。

    一次判定所需的触发时刻，作为 FreezeJudge.judge 的入参。
    """
    triggered_at: float


@dataclass(frozen=True)
class FreezeJudgeDiagnosis:
    """冻结判定诊断 - 判定诊断唯一载体（spec 5.3.1 规则1、design 2.2.1）。

    不可变 frozen dataclass，防跨线程篡改；聚合每次判定的全部可观测字段。
    """
    progress_elapsed_s: float
    backend_active: bool
    current_phase: ExemptPhase
    exempt: bool
    verdict: FreezeVerdict

    def to_log_line(self) -> str:
        """产出可观测日志行，区别豁免/冻结/不冻结（spec 5.3.1 规则2）。"""
        if self.verdict is FreezeVerdict.EXEMPTED:
            return (
                f"已豁免冻结判定（阶段={self.current_phase.value}, "
                f"间隙={self.progress_elapsed_s:.1f}s）"
            )
        if self.verdict is FreezeVerdict.FROZEN:
            return (
                f"判定冻结（间隙={self.progress_elapsed_s:.1f}s, "
                f"后台活跃={self.backend_active}, "
                f"阶段={self.current_phase.value}）"
            )
        return (
            f"判定不冻结（间隙={self.progress_elapsed_s:.1f}s, "
            f"活跃={self.backend_active}）"
        )