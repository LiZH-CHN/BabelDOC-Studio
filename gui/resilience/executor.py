"""韧性执行器（spec 2.2.2、5.2/5.3）

容错主流程状态机编排：分类→决策→重试/熔断/降级。
"""
import logging
from collections.abc import Callable

from gui.resilience.cancellation import CancellationToken
from gui.resilience.diagnosis import ErrorCategory
from gui.resilience.diagnosis import ResilienceConfig
from gui.resilience.diagnosis import StructuredErrorDiagnosis
from gui.resilience.diagnosis import TranslationCancelled
from gui.resilience.error_classifier import ErrorClassifier
from gui.resilience.event_emitter import ResilienceEventEmitter
from gui.resilience.policies import CircuitBreakPolicy
from gui.resilience.policies import RetryPolicy

logger = logging.getLogger(__name__)

_UNKNOWN_FALLBACK = StructuredErrorDiagnosis(
    category=ErrorCategory.UNKNOWN,
    root_cause_type="Unknown",
    root_cause_message="执行器内部异常",
    top_level_type="Unknown",
    top_level_message="执行器内部异常",
    suggestion="请查看日志获取详细信息",
    retryable=False,
    retries_attempted=0,
)


class ResilienceExecutor:
    """韧性执行器 - 单次 execute 调用为一事务，无跨文本残留（spec 2.1.3）"""

    def __init__(
        self,
        classifier: ErrorClassifier,
        retry_policy: RetryPolicy,
        circuit_policy: CircuitBreakPolicy | None,
        cancel_token: CancellationToken,
        emitter: ResilienceEventEmitter,
        config: ResilienceConfig,
        model_switcher: Callable[[str, str, str], None] | None = None,
    ):
        self._classifier = classifier
        self._retry_policy = retry_policy
        self._circuit_policy = circuit_policy
        self._cancel_token = cancel_token
        self._emitter = emitter
        self._config = config
        self._model_switcher = model_switcher
        self._failed_models = []

    def execute(
        self,
        translate_fn: Callable[..., str],
        text: str,
        rate_limit_params,
        metadata: dict,
    ) -> tuple[str | None, StructuredErrorDiagnosis | None]:
        """执行容错编排。

        Returns:
            (译文, None) 成功；(None, 诊断) 失败降级。
        透传 rate_limit_params 以遵守 QPS 配额（spec 5.2.1 规则4）。
        """
        attempt = 0
        switched = False
        self._failed_models = []

        try:
            while True:
                if self._cancel_token.is_cancelled():
                    raise TranslationCancelled()

                try:
                    result = translate_fn(text, rate_limit_params)
                    return result, None
                except TranslationCancelled:
                    raise
                except BaseException as exc:
                    diagnosis = self._classifier.classify(exc, attempt)
                    self._emitter.emit_diagnosis_log(diagnosis)

                    decision = self._retry_policy.decide(
                        diagnosis, attempt, switched
                    )
                    if decision.action == "retry":
                        self._emitter.emit_retry(
                            attempt + 1,
                            decision.delay_seconds,
                            diagnosis.to_summary(self._config.summary_max_len),
                        )
                        cancelled = self._cancel_token.wait_cancellable(
                            decision.delay_seconds, self._config.cancel_step
                        )
                        if cancelled:
                            raise TranslationCancelled() from exc
                        attempt += 1
                        continue

                    if (
                        self._circuit_policy is not None
                        and not switched
                        and self._model_switcher is not None
                    ):
                        switch_decision = self._circuit_policy.decide(
                            diagnosis, attempt, switched
                        )
                        if switch_decision.action == "switch_model":
                            old_model = (
                                metadata.get("model", "") if metadata else ""
                            )
                            self._emitter.emit_circuit_break(
                                old_model,
                                switch_decision.new_model,
                                diagnosis.to_summary(
                                    self._config.summary_max_len
                                ),
                            )
                            self._model_switcher(
                                switch_decision.new_model,
                                self._circuit_policy.fallback_base_url,
                                self._circuit_policy.fallback_api_key,
                            )
                            self._emitter.emit_circuit_break_resumed()
                            self._failed_models.append(
                                (old_model, diagnosis.root_cause_type)
                            )
                            switched = True
                            attempt = 0
                            continue

                    self._emitter.emit_degrade(diagnosis)
                    return None, diagnosis
        except TranslationCancelled:
            raise
        except Exception as e:
            logger.warning("ResilienceExecutor 内部异常降级: %s", e)
            self._emitter.emit_degrade(_UNKNOWN_FALLBACK)
            return None, _UNKNOWN_FALLBACK