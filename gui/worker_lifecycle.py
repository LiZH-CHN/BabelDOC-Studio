"""Worker 生命周期管理器模块

解决重启静默放行、终态非确定性、信号交错问题（spec 5.2.1、6.1）：
- worker_id 单调递增，新旧信号可按 ID 过滤
- finalize 一次性置位，实现"取消优先"确定性收敛
- shutdown_old 取消等待诊断与超时隔离
"""
import logging
import time
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Deque, Dict, Optional

logger = logging.getLogger(__name__)


class TerminalState(Enum):
    """Worker 终态枚举"""
    SUCCESS = "success"
    ERROR = "error"
    CANCELLED = "cancelled"


class LifecycleState(Enum):
    """Worker 生命周期状态枚举"""
    RUNNING = "running"
    CANCELLING = "cancelling"
    ISOLATED = "isolated"
    FINISHED = "finished"


@dataclass
class WorkerRecord:
    """Worker 注册记录（design 2.3.2）"""
    worker_id: int
    worker: object
    state: LifecycleState
    finalized: bool = False
    terminal: Optional[TerminalState] = None
    registered_at: float = 0.0


@dataclass
class ShutdownDiagnostic:
    """取消等待诊断结果（design 2.3.2）"""
    worker_id: int
    stopped: bool
    elapsed_s: float
    isolated: bool
    note: str = ""


class WorkerLifecycleManager:
    """Worker 生命周期管理器"""

    _REGISTRY_CAPACITY = 8

    def __init__(self):
        self._registry: Dict[int, WorkerRecord] = {}
        self._terminal_history: Deque[WorkerRecord] = deque(
            maxlen=self._REGISTRY_CAPACITY
        )
        self._next_id = 1

    def register_worker(self, worker) -> int:
        """注册新 worker，分配单调递增 worker_id（spec 5.2.1 规则5、6.1.2）。"""
        worker_id = self._next_id
        self._next_id += 1
        record = WorkerRecord(
            worker_id=worker_id,
            worker=worker,
            state=LifecycleState.RUNNING,
            registered_at=time.monotonic(),
        )
        self._registry[worker_id] = record
        logger.info("WorkerLifecycleManager 注册 worker_id=%d", worker_id)
        return worker_id

    def finalize(self, worker_id: int,
                 terminal: TerminalState) -> bool:
        """一次性置位终态。

        首次置位返回 True，重复调用返回 False 拦截重复终态
        （spec 6.1.4、5.2.1 规则5）。
        """
        record = self._registry.get(worker_id)
        if record is None:
            logger.warning("WorkerLifecycleManager.finalize 未知 worker_id=%d",
                           worker_id)
            return False
        if record.finalized:
            logger.info(
                "WorkerLifecycleManager.finalize 拦截重复终态 worker_id=%d (%s)",
                worker_id, terminal.value)
            return False
        record.finalized = True
        record.terminal = terminal
        record.state = LifecycleState.FINISHED
        self._terminal_history.append(record)
        self._registry.pop(worker_id, None)
        return True

    def is_active(self, worker_id: int) -> bool:
        """判断 worker 是否仍处于活动态（未终结）。"""
        record = self._registry.get(worker_id)
        if record is None:
            return False
        return record.state in (LifecycleState.RUNNING,
                                LifecycleState.CANCELLING)

    def shutdown_old(self, old_worker,
                     timeout_s: float) -> ShutdownDiagnostic:
        """取消等待诊断与隔离（spec 4.4.1、5.2.1 规则3）。

        调用 cancel() 后 wait(timeout)，超时未停止则隔离信号连接，
        禁止双线程并发（spec 5.2.1 规则1/6、6.1.3）。
        """
        worker_id = getattr(old_worker, "worker_id", 0)
        record = self._registry.get(worker_id)
        if record is not None:
            record.state = LifecycleState.CANCELLING

        if old_worker is None:
            return ShutdownDiagnostic(
                worker_id=worker_id, stopped=True,
                elapsed_s=0.0, isolated=False, note="old_worker 为 None"
            )

        stopped = False
        elapsed = 0.0
        isolated = False
        note = ""

        try:
            if not old_worker.isRunning():
                stopped = True
                note = "未运行"
                self._mark_finished(worker_id, TerminalState.CANCELLED)
                return ShutdownDiagnostic(
                    worker_id=worker_id, stopped=stopped,
                    elapsed_s=0.0, isolated=False, note=note
                )

            cancel_fn = getattr(old_worker, "cancel", None)
            if callable(cancel_fn):
                cancel_fn()

            start = time.monotonic()
            old_worker.wait(int(timeout_s * 1000))
            elapsed = time.monotonic() - start
            stopped = not old_worker.isRunning()

            if not stopped:
                isolated = True
                self._isolate(old_worker)
                note = (
                    f"取消等待超时({elapsed:.2f}s>{timeout_s}s)，已隔离信号"
                )
                logger.warning(
                    "WorkerLifecycleManager.shutdown_old %s (worker_id=%d)",
                    note, worker_id
                )
                if record is not None:
                    record.state = LifecycleState.ISOLATED
            else:
                self._mark_finished(worker_id, TerminalState.CANCELLED)
        except Exception as e:
            logger.warning(
                "WorkerLifecycleManager.shutdown_old 异常: %s (worker_id=%d)",
                e, worker_id
            )
            note = f"异常: {e}"
            isolated = True

        return ShutdownDiagnostic(
            worker_id=worker_id, stopped=stopped,
            elapsed_s=elapsed, isolated=isolated, note=note
        )

    def _isolate(self, worker) -> None:
        """隔离旧 worker：阻止信号递送，禁止双线程并发。"""
        try:
            worker.blockSignals(True)
        except Exception as e:
            logger.warning("blockSignals 隔离失败: %s", e)

    def _mark_finished(self, worker_id: int,
                       terminal: TerminalState) -> None:
        record = self._registry.get(worker_id)
        if record is None:
            return
        record.finalized = True
        record.terminal = terminal
        record.state = LifecycleState.FINISHED
        self._terminal_history.append(record)
        self._registry.pop(worker_id, None)