"""容错数据模型与契约层

定义所有容错组件共享的不可变数据载体（spec 5.4、6.1、6.2、6.3）。
"""
from dataclasses import dataclass
from enum import Enum
from typing import Literal


class ErrorCategory(Enum):
    """API 错误分类（spec 6.1.1/6.1.7）"""
    RATE_LIMIT = "rate_limit"
    AUTH_FAILURE = "auth_failure"
    MODEL_NOT_FOUND = "model_not_found"
    TIMEOUT = "timeout"
    NETWORK = "network"
    QUOTA_EXHAUSTED = "quota_exhausted"
    UNKNOWN = "unknown"

    @property
    def retryable(self) -> bool:
        """可重试类别为 True，永久错误与 UNKNOWN 默认 False（spec 6.1.7）"""
        return self in (
            ErrorCategory.RATE_LIMIT,
            ErrorCategory.TIMEOUT,
            ErrorCategory.NETWORK,
        )


@dataclass(frozen=True)
class StructuredErrorDiagnosis:
    """结构化错误诊断 - 对外错误信息唯一载体（spec 5.4.1、6.1.2-6.1.8）

    沿 __cause__/__context__ 回溯根因，经 CredentialSanitizer 脱敏。
    """
    category: ErrorCategory
    root_cause_type: str
    root_cause_message: str
    top_level_type: str
    top_level_message: str
    suggestion: str
    retryable: bool
    retries_attempted: int = 0

    def to_summary(self, max_len: int = 200) -> str:
        """生成保留根因与类别的截断摘要（spec 5.4.3 异常场景1、6.1.3/6.1.5）。"""
        msg = self.root_cause_message or self.top_level_message
        summary = (
            f"[{self.category.value}] {self.root_cause_type}: {msg}"
            f" | 建议: {self.suggestion}"
        )
        if len(summary) > max_len:
            summary = summary[:max_len] + "...(已截断)"
        return summary


@dataclass(frozen=True)
class ResilienceConfig:
    """容错配置 - 全部为可观测常量（spec 4.4.1、6.2、6.3.1-6.3.2）"""
    max_retries: int = 3
    base_delay: float = 2.0
    max_delay: float = 30.0
    exponential_base: float = 2.0
    cancel_step: float = 0.1
    summary_max_len: int = 200
    switch_threshold: int = 1
    max_switches: int = 1


@dataclass(frozen=True)
class PolicyDecision:
    """容错策略决策（实验性数据契约，spec 6.3.3）"""
    action: Literal["retry", "switch_model", "degrade"]
    delay_seconds: float = 0.0
    new_model: str = ""


class TranslatedFailure(Exception):
    """携带结构化诊断的异常传播载体（spec 4.2.4）

    在 enhanced_do_translate→run_async/run 路径上以异常对象携带诊断向上传播，
    避免裸 str(e) 丢链。
    """
    def __init__(self, diagnosis: StructuredErrorDiagnosis):
        self.diagnosis = diagnosis
        super().__init__(diagnosis.to_summary())


class TranslationCancelled(Exception):
    """取消终态异常（spec 4.2.5、5.2.1 规则6）

    独立终态异常，不携带诊断（取消非错误），用于取消命中时收敛终态。
    """