"""容错策略工厂（spec 2.1.2、6.3.3-6.3.4）

封装"是否配置备用模型"分支决策，替换硬编码分支。
"""
from typing import TYPE_CHECKING

from gui.resilience.diagnosis import ResilienceConfig
from gui.resilience.policies import CircuitBreakPolicy
from gui.resilience.policies import RetryPolicy

if TYPE_CHECKING:
    from gui.translator_backend import TranslationOptions


class ResiliencePolicyFactory:
    """容错策略工厂 - 按配置装配重试与熔断策略"""

    @staticmethod
    def create(
        options: "TranslationOptions",
    ) -> tuple[RetryPolicy, CircuitBreakPolicy | None]:
        config = ResilienceConfig(
            max_retries=options.max_retries,
            base_delay=options.retry_base_delay,
            max_delay=options.retry_max_delay,
            exponential_base=options.retry_exponential_base,
        )
        retry_policy = RetryPolicy(config)

        if options.fallback_model:
            circuit_policy = CircuitBreakPolicy(
                config,
                fallback_model=options.fallback_model,
                fallback_base_url=options.fallback_base_url,
                fallback_api_key=options.fallback_api_key,
            )
            return retry_policy, circuit_policy

        return retry_policy, None