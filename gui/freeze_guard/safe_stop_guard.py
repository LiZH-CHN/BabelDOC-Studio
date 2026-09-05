"""事件循环保护停止器

实现 spec 5.2 安全停止的事件循环保护，替代裸 loop.stop()（根因5），
幂等收敛终态（design 策略5-6）。
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from gui.translation_worker import TranslationWorker


class EventLoopSafeStopper:
    """事件循环保护停止器（design 策略5、2.2.2）。

    替代裸 loop.stop()：安全停止时优先设置取消标志，
    loop.stop() 延迟到事件循环下次空闲时执行（避免同步阻塞进行中
    强行关闭导致 Event loop is closed 级联错误，根因5）。
    """

    def __init__(self) -> None:
        self._stop_requested: bool = False

    def request_stop(self, worker: TranslationWorker) -> bool:
        """安全停止：设取消标志 + 延迟 loop.stop()，幂等。

        Returns:
            True 表示首次触发，False 表示已被拦截（幂等，spec 5.2.1 规则3）。
        """
        if self._stop_requested:
            return False
        self._stop_requested = True
        worker._cancel_requested = True
        loop = worker._loop
        if loop is not None and loop.is_running():
            try:
                loop.call_soon_threadsafe(loop.stop)
            except RuntimeError:
                pass
        return True

    def reset(self) -> None:
        """重置停止器以备下次翻译（design 2.3.2 销毁策略）。"""
        self._stop_requested = False

    @property
    def stop_requested(self) -> bool:
        """是否已请求过安全停止。"""
        return self._stop_requested