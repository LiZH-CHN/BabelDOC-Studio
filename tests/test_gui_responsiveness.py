"""单元测试 - GUI 响应性组件

覆盖 LogThrottle / WorkerLifecycleManager / HeartbeatWatchdog.is_frozen
（spec 6.1.4、6.2.2/3、6.3.1/2/3、5.2.1 规则3/5）。
"""

import time

import pytest


# ============================================================
# 测试桩
# ============================================================

class _FakeSignal:
    def __init__(self):
        self._slots = []

    def connect(self, slot):
        self._slots.append(slot)

    def emit(self, *args):
        for s in self._slots:
            s(*args)


class _FakeTimer:
    def __init__(self):
        self.timeout = _FakeSignal()
        self._interval = 0
        self.started = False

    def setSingleShot(self, v):
        pass

    def setInterval(self, ms):
        self._interval = ms

    def start(self):
        self.started = True

    def stop(self):
        self.started = False

    def trigger(self):
        self.timeout.emit()


class _FakeLogWidget:
    def __init__(self):
        self.appended = []

    def append(self, text):
        self.appended.append(text)


class _FakeWorker:
    def __init__(self, running=True, worker_id=0):
        self._running = running
        self.worker_id = worker_id
        self.signals_blocked = False
        self.cancelled = False
        self.wait_ms = None

    def isRunning(self):
        return self._running

    def cancel(self):
        self.cancelled = True

    def wait(self, ms):
        self.wait_ms = ms

    def blockSignals(self, v):
        self.signals_blocked = v


# ============================================================
# LogThrottle 单元测试（spec 6.3.1/2/3）
# ============================================================

class TestLogThrottle:
    def _make_throttle(self, monkeypatch, max_batch=3):
        import gui.log_throttle as lt
        monkeypatch.setattr(lt, "QTimer", _FakeTimer)
        widget = _FakeLogWidget()
        throttle = lt.LogThrottle(
            widget, merge_window_ms=50, max_batch=max_batch
        )
        return throttle, widget

    def test_critical_level_direct_emit(self, monkeypatch):
        throttle, widget = self._make_throttle(monkeypatch)
        throttle.append("错误", "err line")
        throttle.append("警告", "warn line")
        assert widget.appended == ["err line", "warn line"]
        assert len(throttle._buffer) == 0

    def test_normal_level_batched(self, monkeypatch):
        throttle, widget = self._make_throttle(monkeypatch)
        throttle.append("信息", "a")
        throttle.append("信息", "b")
        assert widget.appended == []
        throttle._timer.trigger()
        assert widget.appended == ["a\nb"]

    def test_max_batch_truncation(self, monkeypatch):
        throttle, widget = self._make_throttle(monkeypatch, max_batch=3)
        for i in range(5):
            throttle.append("信息", f"line{i}")
        throttle._timer.trigger()
        assert len(widget.appended) == 1
        assert "(+2 条已合并)" in widget.appended[0]

    def test_flush_exception_drops_batch(self, monkeypatch):
        throttle, widget = self._make_throttle(monkeypatch)

        def boom(text):
            raise RuntimeError("render fail")

        widget.append = boom
        throttle.append("信息", "a")
        throttle.append("信息", "b")
        throttle._timer.trigger()
        assert len(throttle._buffer) == 0

    def test_empty_flush_noop(self, monkeypatch):
        throttle, widget = self._make_throttle(monkeypatch)
        throttle._timer.trigger()
        assert widget.appended == []


# ============================================================
# WorkerLifecycleManager 单元测试（spec 6.1.4、5.2.1 规则3/5）
# ============================================================

class TestWorkerLifecycleManager:
    def test_worker_id_monotonic(self):
        from gui.worker_lifecycle import WorkerLifecycleManager
        lcm = WorkerLifecycleManager()
        id1 = lcm.register_worker(_FakeWorker())
        id2 = lcm.register_worker(_FakeWorker())
        id3 = lcm.register_worker(_FakeWorker())
        assert id2 == id1 + 1
        assert id3 == id2 + 1

    def test_finalize_once(self):
        from gui.worker_lifecycle import (
            WorkerLifecycleManager, TerminalState,
        )
        lcm = WorkerLifecycleManager()
        wid = lcm.register_worker(_FakeWorker())
        assert lcm.finalize(wid, TerminalState.SUCCESS) is True
        assert lcm.finalize(wid, TerminalState.SUCCESS) is False

    def test_finalize_unknown_id(self):
        from gui.worker_lifecycle import (
            WorkerLifecycleManager, TerminalState,
        )
        lcm = WorkerLifecycleManager()
        assert lcm.finalize(999, TerminalState.ERROR) is False

    def test_shutdown_old_isolated_on_timeout(self):
        from gui.worker_lifecycle import WorkerLifecycleManager
        lcm = WorkerLifecycleManager()
        w = _FakeWorker(running=True, worker_id=0)
        lcm.register_worker(w)
        diag = lcm.shutdown_old(w, timeout_s=0.01)
        assert diag.stopped is False
        assert diag.isolated is True
        assert w.signals_blocked is True
        assert w.cancelled is True

    def test_shutdown_old_stopped_clean(self):
        from gui.worker_lifecycle import WorkerLifecycleManager
        lcm = WorkerLifecycleManager()
        w = _FakeWorker(running=False, worker_id=0)
        lcm.register_worker(w)
        diag = lcm.shutdown_old(w, timeout_s=1.0)
        assert diag.stopped is True
        assert diag.isolated is False

    def test_is_active_transitions(self):
        from gui.worker_lifecycle import (
            WorkerLifecycleManager, TerminalState,
        )
        lcm = WorkerLifecycleManager()
        wid = lcm.register_worker(_FakeWorker())
        assert lcm.is_active(wid) is True
        lcm.finalize(wid, TerminalState.CANCELLED)
        assert lcm.is_active(wid) is False

    def test_shutdown_old_none_worker(self):
        from gui.worker_lifecycle import WorkerLifecycleManager
        lcm = WorkerLifecycleManager()
        diag = lcm.shutdown_old(None, timeout_s=1.0)
        assert diag.stopped is True
        assert diag.note == "old_worker 为 None"


# ============================================================
# HeartbeatWatchdog.is_frozen 单元测试（spec 6.2.2/3）
# ============================================================

class TestHeartbeatWatchdogFrozen:
    def test_not_running_not_frozen(self):
        from gui.fault_tolerance import HeartbeatWatchdog
        wd = HeartbeatWatchdog(timeout=10, freeze_threshold=0.02)
        assert wd.is_frozen(True) is False

    def test_progress_heartbeat_prevents_freeze(self):
        from gui.fault_tolerance import HeartbeatWatchdog
        wd = HeartbeatWatchdog(timeout=10, freeze_threshold=0.02)
        wd.start()
        time.sleep(0.1)
        assert wd.is_frozen(True) is True
        wd.progress_heartbeat()
        assert wd.is_frozen(True) is False

    def test_not_frozen_when_backend_silent(self):
        from gui.fault_tolerance import HeartbeatWatchdog
        wd = HeartbeatWatchdog(timeout=10, freeze_threshold=0.02)
        wd.start()
        time.sleep(0.1)
        assert wd.is_frozen(False) is False

    def test_daemon_heartbeat_does_not_reset_freeze(self):
        from gui.fault_tolerance import HeartbeatWatchdog
        wd = HeartbeatWatchdog(timeout=10, freeze_threshold=0.02)
        wd.start()
        time.sleep(0.1)
        wd.heartbeat()
        assert wd.is_frozen(True) is True

    def test_is_alive_uses_daemon_heartbeat(self):
        from gui.fault_tolerance import HeartbeatWatchdog
        wd = HeartbeatWatchdog(timeout=0.02, freeze_threshold=10.0)
        wd.start()
        time.sleep(0.1)
        assert wd.is_alive() is False