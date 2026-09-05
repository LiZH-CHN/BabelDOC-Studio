"""韧性事件发射器（spec 5.4、4.4.2-4.4.3）

内部事件→Pipeline _emit/Worker 信号的桥接，复用 gui_freeze_fix 呈现通道。
"""
import logging
from typing import Callable, Optional

from gui.resilience.diagnosis import StructuredErrorDiagnosis

logger = logging.getLogger(__name__)


class ResilienceEventEmitter:
    """韧性事件发射器 - 经回调注入解耦，不持有 worker 对象。

    pipeline_emit: TranslationPipeline._emit
    retry_happened_emit/network_paused_emit/network_resumed_emit: Worker 信号 emit
    """

    def __init__(
        self,
        pipeline_emit: Callable[[str, object], None],
        retry_happened_emit: Optional[Callable[[int, float, str], None]] = None,
        network_paused_emit: Optional[Callable[[str], None]] = None,
        network_resumed_emit: Optional[Callable[[], None]] = None,
    ):
        self._emit = pipeline_emit
        self._retry_happened = retry_happened_emit
        self._network_paused = network_paused_emit
        self._network_resumed = network_resumed_emit

    def emit_retry(
        self, attempt: int, delay: float, summary: str
    ) -> None:
        """投递重试事件（spec 5.2.1 规则5）。"""
        try:
            self._emit("log", f"[警告] 第 {attempt} 次重试（等待 {delay:.1f}s）: {summary}")
        except Exception as e:
            logger.warning("emit_retry log 异常降级: %s", e)
        if self._retry_happened is not None:
            try:
                self._retry_happened(attempt, delay, summary)
            except Exception as e:
                logger.warning("emit_retry signal 异常降级: %s", e)

    def emit_circuit_break(
        self, old_model: str, new_model: str, reason: str
    ) -> None:
        """投递主备切换事件（spec 5.3.1 规则4）。

        切换前投递 network_paused，切换完成投递 network_resumed。
        """
        if self._network_paused is not None:
            try:
                self._network_paused(
                    f"主模型 {old_model} 故障，正在切换到备用模型 {new_model}：{reason}"
                )
            except Exception as e:
                logger.warning("emit_circuit_break paused 异常降级: %s", e)

    def emit_circuit_break_resumed(self) -> None:
        """切换完成后投递 network_resumed。"""
        if self._network_resumed is not None:
            try:
                self._network_resumed()
            except Exception as e:
                logger.warning("emit_circuit_break resumed 异常降级: %s", e)

    def emit_degrade(self, diagnosis: StructuredErrorDiagnosis) -> None:
        """投递降级诊断（spec 5.3.1 规则3、4.4.2）。"""
        try:
            self._emit("log", f"[错误] 翻译降级终止: {diagnosis.to_summary()}")
        except Exception as e:
            logger.warning("emit_degrade log 异常降级: %s", e)

    def emit_diagnosis_log(
        self, diagnosis: StructuredErrorDiagnosis
    ) -> None:
        """投递离线排障日志（spec 4.4.3）。"""
        try:
            logger.warning(
                "API 错误诊断: category=%s root=%s:%s retries=%d retryable=%s",
                diagnosis.category.value,
                diagnosis.root_cause_type,
                diagnosis.root_cause_message,
                diagnosis.retries_attempted,
                diagnosis.retryable,
            )
        except Exception as e:
            logger.warning("emit_diagnosis_log 异常降级: %s", e)