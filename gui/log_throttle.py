"""日志合并缓冲器模块

解决 _on_log 逐条同步 append 拖慢主线程问题（spec 5.1.1 规则4、6.3）：
普通日志进入合并队列批量渲染，错误/警告级别立即直发保真。
"""
import logging
import time
from collections import deque
from dataclasses import dataclass
from typing import Deque

from PyQt6.QtCore import QTimer

logger = logging.getLogger(__name__)


@dataclass
class LogEntry:
    """日志条目数据模型（design 2.3.2）"""
    level: str
    message: str
    received_at: float


_CRITICAL_LEVELS = ("错误", "警告")


class LogThrottle:
    """日志合并缓冲器

    - append: 关键级别直发，普通级别入队并重置合并窗口
    - flush: 批量 append，超出 max_batch 截断并附加合并标记
    - 渲染异常丢弃当前批次以保护主线程
    """

    def __init__(self, log_widget, merge_window_ms: int = 50,
                 max_batch: int = 200):
        self._log_widget = log_widget
        self._merge_window_ms = merge_window_ms
        self._max_batch = max_batch
        self._buffer: Deque[LogEntry] = deque()
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.setInterval(merge_window_ms)
        self._timer.timeout.connect(self.flush)

    def append(self, level: str, message: str) -> None:
        """追加日志：关键级别直发保真，普通级别入队（spec 6.3.3）。"""
        try:
            if level in _CRITICAL_LEVELS:
                self._log_widget.append(message)
                return
            self._buffer.append(
                LogEntry(level=level, message=message,
                         received_at=time.monotonic())
            )
            self._restart_timer()
        except Exception as e:
            logger.warning("LogThrottle.append 异常降级: %s", e)

    def flush(self) -> None:
        """合并窗口到期：批量渲染缓冲区。"""
        try:
            if not self._buffer:
                return
            batch = []
            overflow = 0
            while self._buffer:
                if len(batch) >= self._max_batch:
                    overflow += len(self._buffer)
                    self._buffer.clear()
                    break
                batch.append(self._buffer.popleft())
            text = "\n".join(entry.message for entry in batch)
            if overflow > 0:
                text += f"\n(+{overflow} 条已合并)"
            self._log_widget.append(text)
        except Exception as e:
            logger.warning("LogThrottle.flush 异常丢弃批次: %s", e)
            self._buffer.clear()

    def _restart_timer(self) -> None:
        try:
            self._timer.start()
        except Exception as e:
            logger.warning("LogThrottle._restart_timer 异常: %s", e)