"""翻译工作线程模块

TranslationWorker 是 QThread 子类，负责桥接 TranslationPipeline 的异步事件
到 Qt 信号系统，供 MainWindow 的槽函数消费。
"""
import asyncio
import threading
import time

from PyQt6.QtCore import QThread
from PyQt6.QtCore import pyqtSignal

from gui.resilience.diagnosis import TranslatedFailure
from gui.resilience.diagnosis import TranslationCancelled
from gui.translator_backend import TranslationOptions
from gui.translator_backend import TranslationPipeline
from gui.translator_backend import TranslationResult


class TranslationWorker(QThread):
    """翻译工作线程。

    桥接 TranslationPipeline 的 5 种 _emit 事件到 12 个 Qt 信号，
    供 MainWindow 的槽函数消费。核心职责：
    - config dict → TranslationOptions 转换
    - 异步执行 TranslationPipeline.run_async()
    - 事件桥接（含参数翻转、拆分对象、补参数）
    - 周期信号产生（heartbeat/time_updated/token_updated/term_replaced）
    - 取消机制与三态互斥终态保证
    """

    progress_updated = pyqtSignal(str, int, int, int)
    stage_changed = pyqtSignal(str, str)
    log_message = pyqtSignal(str)
    token_updated = pyqtSignal(int, int, int)
    time_updated = pyqtSignal(float, float)
    term_replaced = pyqtSignal(int)
    heartbeat = pyqtSignal()
    retry_happened = pyqtSignal(int, float, str)
    network_paused = pyqtSignal(str)
    network_resumed = pyqtSignal()
    finished_success = pyqtSignal(str, dict)
    finished_error = pyqtSignal(str)

    def __init__(self, config: dict):
        super().__init__()
        self._config = config
        self._options = self._config_to_options(config)
        self.translator = None
        self._cancel_requested = False
        self._start_time = 0.0
        self._loop = None
        self._pipeline = None
        self._finished = False
        self._last_percent = 0
        # worker 身份与终态标志（由 WorkerLifecycleManager 管理，design 2.1.2 模块5）
        self.worker_id: int = 0
        self.finalized: bool = False

    def _config_to_options(self, config: dict) -> TranslationOptions:
        """config dict → TranslationOptions 转换。

        19 字段直传 + 2 键名映射 + 6 冗余键静默忽略。
        """
        return TranslationOptions(
            api_key=config.get("api_key", ""),
            base_url=config.get("base_url", ""),
            model=config.get("model", ""),
            lang_in=config.get("lang_in", "en"),
            lang_out=config.get("lang_out", "zh"),
            lang_out_display=config.get("lang_out_display", "中文"),
            input_file=config.get("input_file", ""),
            output_dir=config.get("output_dir", ""),
            pages=config.get("pages") or "",
            qps=config.get("qps", 4),
            no_dual=config.get("no_dual", False),
            no_mono=config.get("no_mono", False),
            glossary_terms=config.get("glossary_terms", []),
            enable_glossary=config.get("enable_glossary", False),
            enable_multi_engine=config.get("enable_multi_engine", False),
            engine2_model=config.get("multi_engine_model2", ""),
            engine2_base_url=config.get("multi_engine_base_url2", ""),
            engine2_api_key=config.get("multi_engine_api_key2", ""),
            multi_strategy=config.get("multi_engine_strategy", "balanced"),
            enable_adaptive_mt=config.get("enable_adaptive_mt", True),
            enable_ocr=config.get("enable_ocr", False),
            max_retries=config.get("max_retries", 3),
            retry_base_delay=config.get("retry_base_delay", 2.0),
            retry_max_delay=config.get("retry_max_delay", 30.0),
            retry_exponential_base=config.get("retry_exponential_base", 2.0),
            fallback_model=config.get("fallback_model", ""),
            fallback_base_url=config.get("fallback_base_url", ""),
            fallback_api_key=config.get("fallback_api_key", ""),
            skip_references=config.get("skip_references", True),
        )

    def run(self) -> None:
        """QThread 入口：执行翻译流水线并桥接事件。"""
        self._start_time = time.monotonic()
        self._cancel_requested = False
        self._finished = False

        self._pipeline = TranslationPipeline(self._options)
        self._register_callbacks(self._pipeline)
        self._setup_resilience()

        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)

        periodic_thread = threading.Thread(
            target=self._periodic_loop, daemon=True
        )
        periodic_thread.start()

        try:
            self._loop.run_until_complete(self._pipeline.run_async())
        except RuntimeError as e:
            err_str = str(e).lower()
            if ("event loop stopped" in err_str or "stop" in err_str
                    or "event loop is closed" in err_str or "closed" in err_str):
                if not self._finished:
                    self._finished = True
                    self.finished_error.emit("翻译已取消")
            else:
                if not self._finished:
                    self._finished = True
                    self.finished_error.emit(f"{type(e).__name__}: {e}")
        except TranslatedFailure as e:
            if not self._finished:
                self._finished = True
                self.finished_error.emit(e.diagnosis.to_summary())
        except TranslationCancelled:
            if not self._finished:
                self._finished = True
                self.finished_error.emit("翻译已取消")
        except Exception as e:
            if not self._finished:
                self._finished = True
                self.finished_error.emit(f"{type(e).__name__}: {e}")
        finally:
            if self._loop is not None:
                try:
                    self._loop.close()
                except Exception:
                    pass
            if not self._finished:
                self._finished = True
                self.finished_error.emit("翻译已取消")

    def cancel(self) -> None:
        """请求取消翻译。幂等安全。"""
        self._cancel_requested = True
        if self._loop is not None and self._loop.is_running():
            self._loop.stop()

    def _register_callbacks(self, pipeline: TranslationPipeline) -> None:
        """注册 5 个 Pipeline 事件桥接回调。"""
        pipeline.on("stage_changed", self._bridge_stage_changed)
        pipeline.on("progress", self._bridge_progress)
        pipeline.on("log", self._bridge_log)
        pipeline.on("completed", self._bridge_completed)
        pipeline.on("error", self._bridge_error)

    def _setup_resilience(self) -> None:
        """装配容错执行器并注入到 Pipeline（Constructor Injection）。"""
        try:
            from gui.resilience.cancellation import CancellationToken
            from gui.resilience.diagnosis import ResilienceConfig
            from gui.resilience.error_classifier import DefaultErrorClassifier
            from gui.resilience.event_emitter import ResilienceEventEmitter
            from gui.resilience.executor import ResilienceExecutor
            from gui.resilience.policy_factory import ResiliencePolicyFactory

            retry_policy, circuit_policy = ResiliencePolicyFactory.create(
                self._options
            )
            config = ResilienceConfig(
                max_retries=self._options.max_retries,
                base_delay=self._options.retry_base_delay,
                max_delay=self._options.retry_max_delay,
                exponential_base=self._options.retry_exponential_base,
            )
            cancel_token = CancellationToken(lambda: self._cancel_requested)
            emitter = ResilienceEventEmitter(
                pipeline_emit=self._pipeline._emit,
                retry_happened_emit=self.retry_happened.emit,
                network_paused_emit=self.network_paused.emit,
                network_resumed_emit=self.network_resumed.emit,
            )
            executor = ResilienceExecutor(
                classifier=DefaultErrorClassifier(),
                retry_policy=retry_policy,
                circuit_policy=circuit_policy,
                cancel_token=cancel_token,
                emitter=emitter,
                config=config,
                model_switcher=lambda m, u, k: (
                    self._pipeline.interceptor_translator.switch_model(m, u, k)
                    if self._pipeline and self._pipeline.interceptor_translator
                    else None
                ),
            )
            self._pipeline.resilience_executor = executor
        except Exception as e:
            try:
                self.log_message.emit(f"[桥接异常] 容错装配失败: {e}")
            except Exception:
                pass

    def _bridge_stage_changed(self, stage_value: str) -> None:
        """桥接 stage_changed 事件：补第二参数 description。"""
        try:
            self.stage_changed.emit(stage_value, stage_value)
        except Exception as e:
            try:
                self.log_message.emit(f"[桥接异常] {e}")
            except Exception:
                pass

    def _bridge_progress(
        self, progress: int, stage: str, current: int, total: int
    ) -> None:
        """桥接 progress 事件：翻转参数顺序 (int,str,int,int)→(str,int,int,int)。"""
        try:
            self._last_percent = progress
            self.progress_updated.emit(stage, progress, current, total)
        except Exception as e:
            try:
                self.log_message.emit(f"[桥接异常] {e}")
            except Exception:
                pass

    def _bridge_log(self, msg: str) -> None:
        """桥接 log 事件：直传。"""
        try:
            self.log_message.emit(msg)
        except Exception:
            pass

    def _bridge_completed(self, result: TranslationResult) -> None:
        """桥接 completed 事件：拆分 result 对象为 (output_path, stats)。

        核心根因修复点：确保 finished_success 传递的是 result.output_path
        而非状态文本"翻译完成"。
        """
        try:
            output_path = result.output_path
            stats = self._enrich_stats(result.stats, result)
            self._finished = True
            self.finished_success.emit(output_path, stats)
        except Exception as e:
            self._finished = True
            try:
                self.finished_error.emit(f"[完成桥接异常] {e}")
            except Exception:
                pass

    def _bridge_error(self, error_message: str) -> None:
        """桥接 error 事件：直传。"""
        self._finished = True
        try:
            self.finished_error.emit(error_message)
        except Exception:
            pass

    def _enrich_stats(self, stats: dict, result: TranslationResult) -> dict:
        """补全 stats 字典至 UI 期望的 12 字段。

        get_stats() 返回 6 字段，UI 期望 12 字段。
        token 明细从 cost_tracker.records 聚合。
        """
        enriched = dict(stats) if stats else {}

        interceptor = getattr(self._pipeline, "interceptor_translator", None)
        records = []
        if interceptor is not None:
            cost_tracker = getattr(interceptor, "cost_tracker", None)
            if cost_tracker is not None:
                records = getattr(cost_tracker, "records", [])

        prompt_tokens = sum(
            getattr(r, "prompt_tokens", 0) for r in records
        )
        completion_tokens = sum(
            getattr(r, "completion_tokens", 0) for r in records
        )
        cached_tokens = sum(
            getattr(r, "cached_tokens", 0) for r in records
        )

        # cost_tracker.records 无调用点恒空；token 明细以 get_stats() 的
        # 会话累计计数为准（records 非空时仍优先用其聚合）
        enriched.setdefault("prompt_tokens", prompt_tokens or stats.get("prompt_tokens", 0))
        enriched.setdefault(
            "completion_tokens", completion_tokens or stats.get("completion_tokens", 0)
        )
        enriched.setdefault("cached_tokens", cached_tokens or stats.get("cached_tokens", 0))
        enriched.setdefault(
            "total_tokens", (prompt_tokens + completion_tokens) or stats.get("tokens", 0)
        )
        enriched.setdefault("model", self._options.model)
        enriched.setdefault("total_time", time.monotonic() - self._start_time)

        return enriched

    def _periodic_loop(self) -> None:
        """守护线程：周期性产生 heartbeat/time_updated/token_updated/term_replaced 信号。"""
        while not self._cancel_requested and not self._finished:
            time.sleep(2)
            if self._cancel_requested or self._finished:
                break

            try:
                self.heartbeat.emit()
            except Exception:
                pass

            try:
                elapsed = time.monotonic() - self._start_time
                if self._last_percent > 0:
                    remaining = elapsed / self._last_percent * (
                        100 - self._last_percent
                    )
                else:
                    remaining = -1.0
                self.time_updated.emit(elapsed, remaining)
            except Exception:
                pass

            interceptor = getattr(self._pipeline, "interceptor_translator", None)
            if interceptor is not None:
                try:
                    self.translator = interceptor.base
                except Exception:
                    pass

                try:
                    cost_tracker = getattr(interceptor, "cost_tracker", None)
                    records = (
                        getattr(cost_tracker, "records", [])
                        if cost_tracker is not None
                        else []
                    )
                    sum_prompt = sum(
                        getattr(r, "prompt_tokens", 0) for r in records
                    )
                    sum_completion = sum(
                        getattr(r, "completion_tokens", 0) for r in records
                    )
                    self.token_updated.emit(
                        sum_prompt, sum_completion,
                        sum_prompt + sum_completion,
                    )
                except Exception:
                    pass

                try:
                    stats = interceptor.get_stats()
                    self.term_replaced.emit(stats.get("auto_fixes", 0))
                except Exception:
                    pass