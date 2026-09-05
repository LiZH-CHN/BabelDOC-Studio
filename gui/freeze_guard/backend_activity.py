"""后台活跃窗口实现

替代 MainWindow._backend_emitting 恒真 bool（根因1），提供基于时间窗口的
实时后台活跃判定（spec 6.2、design 策略1）。
"""
import time


class BackendActivityWindow:
    """后台活跃窗口 - 基于"近期时间窗口内是否有日志输出"实时判定（spec 6.2）。

    取代"曾经输出过日志"的历史标志恒真语义：每条日志到达时刷新时间戳，
    窗口内无新日志即自然回落为假（spec 5.1.1 规则1）。
    """

    def __init__(self, activity_window_s: float) -> None:
        """初始化活跃窗口。

        Args:
            activity_window_s: 活跃窗口时长（秒），最近一条日志距今
                               <= 此值即视为活跃（spec 6.2.3）。
        """
        if activity_window_s <= 0:
            raise ValueError("activity_window_s 必须为正数")
        self._activity_window_s = activity_window_s
        self._last_log_ts: float = 0.0

    def on_log(self) -> None:
        """每条日志到达时刷新活跃时间戳（单调时钟，spec 6.2 生命周期）。

        由 MainWindow._on_log 调用，与推进心跳更新同步执行。
        """
        self._last_log_ts = time.monotonic()

    def is_active(self) -> bool:
        """最近一条日志距今 <= 活跃窗口即视为活跃（spec 6.2 语义）。

        窗口内无新日志自然回落为假；O(1) 时间戳比较不阻塞主线程
        （spec 4.1.3）。初始状态（last_log_ts=0.0）恒为不活跃。
        """
        if self._last_log_ts == 0.0:
            return False
        return time.monotonic() - self._last_log_ts <= self._activity_window_s

    def reset(self) -> None:
        """翻译结束时置为不活跃（last_log_ts=0.0，安全降级，spec 6.2）。

        由 _on_translation_success/_on_translation_error 调用。
        """
        self._last_log_ts = 0.0