"""进程创建取证看门狗。

后台每秒枚举进程，把「新出现」的可疑进程（PowerShell/cmd/conhost/脚本宿主/
本程序自身）连同父进程 PID 与命令行写入日志，用于定位“弹窗”来源：
若弹窗由本程序子进程引起，日志中必能查到对应记录与父进程链。

默认开启；开销为每秒一次进程枚举（仅限名称过滤后记录，30s 限流）。
"""
from __future__ import annotations

import logging
import threading
import time

import psutil

logger = logging.getLogger(__name__)

# 需要记录的新进程名（小写）
_WATCH_NAMES = {
    "powershell.exe",
    "pwsh.exe",
    "cmd.exe",
    "conhost.exe",
    "wscript.exe",
    "cscript.exe",
}

# 本程序相关进程名包含的关键字（小写匹配）
_SELF_KEYWORD = "babeldoc"

_LOG_THROTTLE_S = 30.0


class ProcessWatchdog:
    def __init__(self, interval: float = 1.0) -> None:
        self.interval = interval
        self._known_pids: set[int] = set()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_log: dict[tuple[str, int], float] = {}

    def start(self) -> None:
        try:
            self._known_pids = {p.pid for p in psutil.process_iter(["pid"])}
        except Exception as e:
            logger.warning("进程取证初始化失败：%s", e)
            return
        self._thread = threading.Thread(
            target=self._loop, name="proc-watchdog", daemon=True
        )
        self._thread.start()
        logger.info("进程取证看门狗已启动（记录新出现的 PowerShell/cmd/本程序子进程）")

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._scan()
            except Exception:
                pass
            self._stop_event.wait(self.interval)

    def _scan(self) -> None:
        now = time.time()
        for proc in psutil.process_iter(
            ["pid", "name", "ppid", "cmdline"]
        ):
            pid = proc.info.get("pid")
            if pid is None or pid in self._known_pids:
                continue
            self._known_pids.add(pid)
            name = (proc.info.get("name") or "").lower()
            if name not in _WATCH_NAMES and _SELF_KEYWORD not in name:
                continue
            ppid = proc.info.get("ppid")
            cmdline = " ".join(proc.info.get("cmdline") or [])[:300]
            key = (name, ppid or 0)
            if now - self._last_log.get(key, 0.0) < _LOG_THROTTLE_S:
                continue
            self._last_log[key] = now
            logger.info(
                "新进程 pid=%s name=%s ppid=%s cmd=%s",
                pid,
                name,
                ppid,
                cmdline,
            )

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
