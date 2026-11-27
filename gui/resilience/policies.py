"""容错策略与工厂（spec 5.2/5.3）

可重试错误退避决策、主备熔断切换决策、降级终止决策，工厂封装分支装配。
"""
from abc import ABC
from abc import abstractmethod
from typing import TYPE_CHECKING

from gui.resilience.diagnosis import PolicyDecision
from gui.resilience.diagnosis import ResilienceConfig
from gui.resilience.diagnosis import StructuredErrorDiagnosis

if TYPE_CHECKING:
    pass


class ResiliencePolicy(ABC):
    """容错策略接口（spec 2.2.2）"""

    @abstractmethod
    def decide(
        self,
        diagnosis: StructuredErrorDiagnosis,
        attempt: int,
        switched: bool,
    ) -> PolicyDecision:
        """根据诊断与当前状态给出决策。"""


class RetryPolicy(ResiliencePolicy):
    """指数退避重试策略（spec 5.2.1 规则1-3）

    幂等：不持有可变跨调用状态，退避时长被 max_delay 截断。
    """

    def __init__(self, config: ResilienceConfig):
        self._config = config

    def decide(
        self,
        diagnosis: StructuredErrorDiagnosis,
        attempt: int,
        switched: bool,
    ) -> PolicyDecision:
        if diagnosis.retryable and attempt < self._config.max_retries:
            delay = min(
                self._config.base_delay
                * (self._config.exponential_base ** attempt),
                self._config.max_delay,
            )
            return PolicyDecision(
                action="retry", delay_seconds=delay, new_model=""
            )
        return PolicyDecision(action="degrade", delay_seconds=0.0, new_model="")


class CircuitBreakPolicy(ResiliencePolicy):
    """主备熔断切换策略（spec 5.3.1 规则1-2）

    主模型故障且未切换返回 switch_model，已切换则不再切换（防主备循环）。
    _switch_count 单调递增至 max_switches。
    """

    def __init__(
        self,
        config: ResilienceConfig,
        fallback_model: str,
        fallback_base_url: str = "",
        fallback_api_key: str = "",
    ):
        if not fallback_model:
            raise ValueError("fallback_model 不能为空")
        self._config = config
        self._fallback_model = fallback_model
        self._fallback_base_url = fallback_base_url
        self._fallback_api_key = fallback_api_key
        self._switch_count = 0

    def decide(
        self,
        diagnosis: StructuredErrorDiagnosis,
        attempt: int,
        switched: bool,
    ) -> PolicyDecision:
        if not switched and self._switch_count < self._config.max_switches:
            self._switch_count += 1
            return PolicyDecision(
                action="switch_model",
                delay_seconds=0.0,
                new_model=self._fallback_model,
            )
        return PolicyDecision(action="degrade", delay_seconds=0.0, new_model="")

    @property
    def fallback_model(self) -> str:
        return self._fallback_model

    @property
    def fallback_base_url(self) -> str:
        return self._fallback_base_url

    @property
    def fallback_api_key(self) -> str:
        return self._fallback_api_key