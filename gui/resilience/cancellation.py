"""取消令牌（spec 2.2.2、4.1.1、5.2.1 规则6）

分片退避与取消探测，使退避等待不阻塞 GUI 主线程且取消响应延迟 ≤ step。
"""
import time
from collections.abc import Callable


class CancellationToken:
    """取消令牌 - 解耦对 TranslationWorker._cancel_requested 的读取。

    经 cancel_probe 回调探测取消状态，退避用 time.sleep(step) 分片循环
    （enhanced_do_translate 运行于 executor 线程，不阻塞 GUI 主线程与事件循环）。
    """

    def __init__(self, cancel_probe: Callable[[], bool]):
        self._cancel_probe = cancel_probe

    def is_cancelled(self) -> bool:
        """探测是否已取消。Worker 终态后探测恒为 False（安全降级）。"""
        try:
            return bool(self._cancel_probe())
        except Exception:
            return False

    def wait_cancellable(self, seconds: float, step: float = 0.1) -> bool:
        """分片等待，被取消立即返回 True，等完返回 False。

        Args:
            seconds: 总等待秒数
            step: 分片步长（≤0.1s），每片后查 is_cancelled()
        """
        if seconds <= 0:
            return self.is_cancelled()
        if step <= 0:
            step = 0.1
        elapsed = 0.0
        while elapsed < seconds:
            if self.is_cancelled():
                return True
            sleep_slice = min(step, seconds - elapsed)
            time.sleep(sleep_slice)
            elapsed += sleep_slice
        return self.is_cancelled()