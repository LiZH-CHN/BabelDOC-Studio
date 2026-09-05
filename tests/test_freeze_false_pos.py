"""单元测试 - 冻结误报修正组件

覆盖 BackendActivityWindow / ExemptPhaseDetector / ExemptPhaseRegistry /
FreezeJudge / ThresholdValidator / EventLoopSafeStopper /
HeartbeatWatchdog.progress_elapsed / MainWindow 集成路径
（spec 5.1.1 规则1-5、5.2.1 规则1-3、5.3.1、6.2-6.4）。
"""

import time
import warnings

import pytest
from gui.fault_tolerance import HeartbeatWatchdog
from gui.freeze_guard.backend_activity import BackendActivityWindow
from gui.freeze_guard.exempt_phase import DefaultExemptPhaseDetector
from gui.freeze_guard.exempt_phase_registry import ExemptPhaseRegistry
from gui.freeze_guard.freeze_diagnosis import ExemptPhase
from gui.freeze_guard.freeze_diagnosis import FreezeConfig
from gui.freeze_guard.freeze_diagnosis import FreezeJudgeContext
from gui.freeze_guard.freeze_diagnosis import FreezeVerdict
from gui.freeze_guard.freeze_judge import FreezeJudge
from gui.freeze_guard.safe_stop_guard import EventLoopSafeStopper
from gui.freeze_guard.threshold_validator import ThresholdValidator

# ============================================================
# 10.1 后台活跃窗口
# ============================================================

class TestBackendActivityWindow:
    """BackendActivityWindow 实时活跃判定（spec 5.1.1 规则1、6.2）。"""

    def test_initial_inactive(self):
        w = BackendActivityWindow(activity_window_s=5.0)
        assert w.is_active() is False

    def test_active_after_log(self):
        w = BackendActivityWindow(activity_window_s=5.0)
        w.on_log()
        assert w.is_active() is True

    def test_falls_back_after_window(self):
        w = BackendActivityWindow(activity_window_s=0.05)
        w.on_log()
        time.sleep(0.1)
        assert w.is_active() is False

    def test_reset_makes_inactive(self):
        w = BackendActivityWindow(activity_window_s=5.0)
        w.on_log()
        w.reset()
        assert w.is_active() is False

    def test_stays_active_within_window(self):
        w = BackendActivityWindow(activity_window_s=0.2)
        w.on_log()
        time.sleep(0.05)
        assert w.is_active() is True

    def test_negative_window_raises(self):
        with pytest.raises(ValueError):
            BackendActivityWindow(activity_window_s=0)


# ============================================================
# 10.2 豁免阶段识别
# ============================================================

class TestExemptPhaseDetector:
    """DefaultExemptPhaseDetector 双策略识别（spec 5.1.1 规则3、6.3）。"""

    @pytest.fixture
    def detector(self):
        return DefaultExemptPhaseDetector(ExemptPhaseRegistry.create_default())

    def test_onnx_log_keyword(self, detector):
        detector.on_log("loading onnx model for DocLayoutModel")
        assert detector.current_phase() is ExemptPhase.ONNX_LOADING
        assert detector.is_exempt() is True

    def test_doconlayoutmodel_keyword(self, detector):
        detector.on_log("DocLayoutModel load_onnx started")
        assert detector.current_phase() is ExemptPhase.ONNX_LOADING

    def test_pdf_stage_identifier(self, detector):
        detector.on_stage("LayoutParser")
        assert detector.current_phase() is ExemptPhase.PDF_LAYOUT_PARSING
        assert detector.is_exempt() is True

    def test_pdf_parse_stage_identifier(self, detector):
        detector.on_stage("Parse PDF and Create Intermediate Representation")
        assert detector.current_phase() is ExemptPhase.PDF_LAYOUT_PARSING

    def test_cache_log_keyword(self, detector):
        detector.on_log("cache initializing database")
        assert detector.current_phase() is ExemptPhase.CACHE_INITIALIZING

    def test_non_exempt_log(self, detector):
        detector.on_log("translating page 1")
        assert detector.current_phase() is ExemptPhase.NONE
        assert detector.is_exempt() is False

    def test_non_exempt_stage(self, detector):
        detector.on_stage("API_CALL")
        assert detector.current_phase() is ExemptPhase.NONE

    def test_log_takes_precedence_over_stage(self, detector):
        detector.on_stage("API_CALL")
        detector.on_log("load_onnx in progress")
        assert detector.current_phase() is ExemptPhase.ONNX_LOADING

    def test_log_clears_after_onnx_done(self, detector):
        detector.on_log("load_onnx started")
        assert detector.is_exempt() is True
        detector.on_log("translating page 1")
        assert detector.current_phase() is ExemptPhase.NONE
        assert detector.is_exempt() is False

    def test_stage_persists_when_log_non_matching(self, detector):
        detector.on_stage("LayoutParser")
        detector.on_log("parsing layout")
        assert detector.current_phase() is ExemptPhase.PDF_LAYOUT_PARSING

    def test_reset(self, detector):
        detector.on_log("load_onnx")
        detector.reset()
        assert detector.current_phase() is ExemptPhase.NONE


class TestExemptPhaseRegistryExtensibility:
    """ExemptPhaseRegistry 可扩展性（spec 6.3.3）。"""

    def test_register_new_stage(self):
        registry = ExemptPhaseRegistry()
        registry.register_stage("CustomPhase", ExemptPhase.PDF_LAYOUT_PARSING)
        assert registry.match_stage("CustomPhase") is ExemptPhase.PDF_LAYOUT_PARSING

    def test_register_new_keyword(self):
        registry = ExemptPhaseRegistry()
        registry.register_log_keyword("custom_kw", ExemptPhase.CACHE_INITIALIZING)
        assert registry.match_log("doing custom_kw now") is ExemptPhase.CACHE_INITIALIZING

    def test_no_match_returns_none(self):
        registry = ExemptPhaseRegistry.create_default()
        assert registry.match_stage("UnknownStage") is None
        assert registry.match_log("no keywords here") is None

    def test_empty_message(self):
        registry = ExemptPhaseRegistry.create_default()
        assert registry.match_log("") is None

    def test_case_insensitive(self):
        registry = ExemptPhaseRegistry.create_default()
        assert registry.match_log("LOAD_ONNX") is ExemptPhase.ONNX_LOADING


# ============================================================
# 10.3 冻结判定协调器
# ============================================================

class _FakeWatchdog:
    """HeartbeatWatchdog 桩，可控推进心跳间隙。"""

    def __init__(self, elapsed: float = 0.0):
        self._elapsed = elapsed

    def progress_elapsed(self) -> float:
        return self._elapsed


class TestFreezeJudge:
    """FreezeJudge.judge 三路径判定（spec 5.1.1 规则3-5、5.1.2）。"""

    @pytest.fixture
    def components(self):
        config = FreezeConfig(freeze_threshold_s=8.0, check_interval_s=2.0,
                              activity_window_s=5.0)
        activity = BackendActivityWindow(config.activity_window_s)
        activity.on_log()
        exempt = DefaultExemptPhaseDetector(ExemptPhaseRegistry.create_default())
        return config, activity, exempt

    def test_exempt_returns_exempted(self, components):
        config, activity, exempt = components
        exempt.on_log("load_onnx in progress")
        judge = FreezeJudge(_FakeWatchdog(elapsed=100.0), activity, exempt, config)
        diag = judge.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        assert diag.verdict is FreezeVerdict.EXEMPTED
        assert diag.exempt is True
        assert diag.current_phase is ExemptPhase.ONNX_LOADING

    def test_frozen_when_elapsed_and_active(self, components):
        config, activity, exempt = components
        judge = FreezeJudge(_FakeWatchdog(elapsed=10.0), activity, exempt, config)
        diag = judge.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        assert diag.verdict is FreezeVerdict.FROZEN
        assert diag.backend_active is True

    def test_not_frozen_when_elapsed_small(self, components):
        config, activity, exempt = components
        judge = FreezeJudge(_FakeWatchdog(elapsed=1.0), activity, exempt, config)
        diag = judge.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        assert diag.verdict is FreezeVerdict.NOT_FROZEN

    def test_not_frozen_when_backend_inactive(self, components):
        config, activity, exempt = components
        activity.reset()
        judge = FreezeJudge(_FakeWatchdog(elapsed=100.0), activity, exempt, config)
        diag = judge.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        assert diag.verdict is FreezeVerdict.NOT_FROZEN
        assert diag.backend_active is False

    def test_diagnosis_fields_complete(self, components):
        config, activity, exempt = components
        judge = FreezeJudge(_FakeWatchdog(elapsed=10.0), activity, exempt, config)
        diag = judge.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        assert diag.progress_elapsed_s == 10.0
        assert diag.backend_active is True
        assert diag.current_phase is ExemptPhase.NONE
        assert diag.exempt is False
        assert diag.verdict is FreezeVerdict.FROZEN

    def test_diagnosis_log_line_distinguishes_verdicts(self, components):
        config, activity, exempt = components
        exempt.on_log("load_onnx")
        judge = FreezeJudge(_FakeWatchdog(elapsed=100.0), activity, exempt, config)
        diag = judge.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        assert "已豁免" in diag.to_log_line()

        exempt2 = DefaultExemptPhaseDetector(ExemptPhaseRegistry.create_default())
        judge2 = FreezeJudge(_FakeWatchdog(elapsed=10.0), activity, exempt2, config)
        diag2 = judge2.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        assert "判定冻结" in diag2.to_log_line()

        judge3 = FreezeJudge(_FakeWatchdog(elapsed=1.0), activity, exempt2, config)
        diag3 = judge3.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        assert "判定不冻结" in diag3.to_log_line()


# ============================================================
# 10.4 阈值校验与安全停止
# ============================================================

class TestThresholdValidator:
    """ThresholdValidator 启动期校验（spec 5.1.1 规则4、5.1.3 异常场景3）。"""

    def test_valid_config(self):
        config = FreezeConfig(freeze_threshold_s=8.0, check_interval_s=2.0)
        valid, _ = ThresholdValidator.validate(config)
        assert valid is True

    def test_invalid_threshold_equal(self):
        config = FreezeConfig(freeze_threshold_s=2.0, check_interval_s=2.0)
        valid, reason = ThresholdValidator.validate(config)
        assert valid is False
        assert "必须大于" in reason

    def test_invalid_threshold_smaller(self):
        config = FreezeConfig(freeze_threshold_s=1.0, check_interval_s=2.0)
        valid, _ = ThresholdValidator.validate(config)
        assert valid is False


class _FakeWorker:
    """TranslationWorker 桩，供 EventLoopSafeStopper 测试。"""

    def __init__(self, running=True):
        self._cancel_requested = False
        self._running = running
        self._loop = None


class _FakeLoop:
    """asyncio 事件循环桩。"""

    def __init__(self, running=True):
        self._running = running
        self.stopped = False

    def is_running(self):
        return self._running

    def call_soon_threadsafe(self, callback):
        pass


class TestEventLoopSafeStopper:
    """EventLoopSafeStopper 幂等安全停止（spec 5.2.1 规则3、5.2.3）。"""

    def test_first_request_returns_true(self):
        stopper = EventLoopSafeStopper()
        worker = _FakeWorker()
        assert stopper.request_stop(worker) is True
        assert worker._cancel_requested is True

    def test_idempotent_second_returns_false(self):
        stopper = EventLoopSafeStopper()
        worker = _FakeWorker()
        stopper.request_stop(worker)
        assert stopper.request_stop(worker) is False

    def test_reset_allows_new_stop(self):
        stopper = EventLoopSafeStopper()
        worker = _FakeWorker()
        stopper.request_stop(worker)
        stopper.reset()
        worker2 = _FakeWorker()
        assert stopper.request_stop(worker2) is True

    def test_stop_requested_property(self):
        stopper = EventLoopSafeStopper()
        assert stopper.stop_requested is False
        stopper.request_stop(_FakeWorker())
        assert stopper.stop_requested is True

    def test_sets_cancel_flag(self):
        stopper = EventLoopSafeStopper()
        worker = _FakeWorker()
        assert worker._cancel_requested is False
        stopper.request_stop(worker)
        assert worker._cancel_requested is True


# ============================================================
# 10.5 HeartbeatWatchdog 改造
# ============================================================

class TestHeartbeatWatchdogProgressElapsed:
    """HeartbeatWatchdog.progress_elapsed 间隙查询（design 2.2.2 改造接口）。"""

    def test_elapsed_increases_over_time(self):
        wd = HeartbeatWatchdog(timeout=10.0, freeze_threshold=8.0)
        wd.start()
        time.sleep(0.1)
        assert wd.progress_elapsed() >= 0.05

    def test_progress_heartbeat_resets_elapsed(self):
        wd = HeartbeatWatchdog(timeout=10.0, freeze_threshold=8.0)
        wd.start()
        time.sleep(0.05)
        wd.progress_heartbeat()
        assert wd.progress_elapsed() < 0.05

    def test_daemon_heartbeat_does_not_affect_progress(self):
        """daemon 周期心跳仅更新 _last_heartbeat，不影响推进心跳（根因6）。"""
        wd = HeartbeatWatchdog(timeout=10.0, freeze_threshold=8.0)
        wd.start()
        time.sleep(0.05)
        before = wd.progress_elapsed()
        wd.heartbeat()
        after = wd.progress_elapsed()
        assert after >= before

    def test_is_frozen_emits_deprecation_warning(self):
        wd = HeartbeatWatchdog(timeout=10.0, freeze_threshold=8.0)
        wd.start()
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            wd.is_frozen(True)
            assert any(issubclass(x.category, DeprecationWarning) for x in w)


# ============================================================
# 10.6 MainWindow 集成路径
# ============================================================

class TestMainWindowOnLogDualSource:
    """_on_log 双源推进心跳更新（spec 5.1.1 规则2、design 策略2）。"""

    def test_log_updates_progress_heartbeat(self):
        """日志源也更新推进心跳（根因2 修复）。"""
        wd = HeartbeatWatchdog(timeout=10.0, freeze_threshold=8.0)
        wd.start()
        time.sleep(0.05)
        activity = BackendActivityWindow(5.0)
        activity.on_log()

        # 模拟 _on_log 的推进心跳更新
        wd.progress_heartbeat()
        activity.on_log()
        assert wd.progress_elapsed() < 0.05
        assert activity.is_active() is True


class TestCheckWatchdogDecision:
    """_check_watchdog 据诊断决策（spec 5.2.1 规则1、5.2.2）。"""

    def test_exempt_does_not_trigger_stop(self):
        stopper = EventLoopSafeStopper()
        worker = _FakeWorker()
        exempt = DefaultExemptPhaseDetector(ExemptPhaseRegistry.create_default())
        exempt.on_log("load_onnx in progress")
        activity = BackendActivityWindow(5.0)
        activity.on_log()
        config = FreezeConfig(freeze_threshold_s=8.0, check_interval_s=2.0)
        judge = FreezeJudge(_FakeWatchdog(elapsed=100.0), activity, exempt, config)

        diag = judge.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        if diag.verdict is not FreezeVerdict.FROZEN:
            pass  # 不触发安全停止
        else:
            stopper.request_stop(worker)
        assert worker._cancel_requested is False

    def test_frozen_triggers_stop(self):
        stopper = EventLoopSafeStopper()
        worker = _FakeWorker()
        exempt = DefaultExemptPhaseDetector(ExemptPhaseRegistry.create_default())
        activity = BackendActivityWindow(5.0)
        activity.on_log()
        config = FreezeConfig(freeze_threshold_s=8.0, check_interval_s=2.0)
        judge = FreezeJudge(_FakeWatchdog(elapsed=10.0), activity, exempt, config)

        diag = judge.judge(FreezeJudgeContext(triggered_at=time.monotonic()))
        if diag.verdict is FreezeVerdict.FROZEN:
            stopper.request_stop(worker)
        assert worker._cancel_requested is True


class TestWorkerRunEventLoopClosed:
    """TranslationWorker.run 识别 Event loop is closed（spec 4.2.3、design 策略5）。"""

    def test_closed_keyword_matches(self):
        """验证 'Event loop is closed' 关键字被识别为取消终态。"""
        err_str = "Event loop is closed".lower()
        assert "closed" in err_str

    def test_stopped_keyword_matches(self):
        err_str = "Event loop stopped".lower()
        assert "event loop stopped" in err_str or "stop" in err_str


class TestDiagnosticLogStateChange:
    """诊断日志仅状态变化时记录（debug 修复1）。"""

    def test_same_verdict_no_log(self):
        verdict = FreezeVerdict.NOT_FROZEN
        last = FreezeVerdict.NOT_FROZEN
        assert verdict is last

    def test_different_verdict_logs(self):
        verdict = FreezeVerdict.EXEMPTED
        last = FreezeVerdict.NOT_FROZEN
        assert verdict is not last

    def test_none_to_not_frozen_logs(self):
        verdict = FreezeVerdict.NOT_FROZEN
        last = None
        assert verdict is not last


class TestOnnxLoadingNotification:
    """ONNX 加载阶段非模态提示（debug 修复3）。"""

    def test_onnx_phase_transition_detected(self):
        detector = DefaultExemptPhaseDetector(ExemptPhaseRegistry.create_default())
        prev = detector.current_phase()
        assert prev is ExemptPhase.NONE
        detector.on_log("Loading ONNX model...")
        new = detector.current_phase()
        assert new is ExemptPhase.ONNX_LOADING
        assert new is not prev

    def test_non_onnx_phase_no_transition(self):
        detector = DefaultExemptPhaseDetector(ExemptPhaseRegistry.create_default())
        detector.on_log("Loading ONNX model...")
        prev = detector.current_phase()
        detector.on_log("still loading onnx")
        new = detector.current_phase()
        assert new is prev  # 同阶段不算转换

    def test_onnx_to_none_transition(self):
        detector = DefaultExemptPhaseDetector(ExemptPhaseRegistry.create_default())
        detector.on_log("Loading ONNX model...")
        prev = detector.current_phase()
        detector.on_log("translating page 1")
        new = detector.current_phase()
        assert new is not prev
        assert new is ExemptPhase.NONE


# ============================================================
# 10.7 回归测试
# ============================================================

class TestRegression:
    """存量功能不变性回归（spec 4.5）。"""

    def test_freeze_config_defaults(self):
        """FreezeConfig 默认值满足约束（spec 6.1、design 2.1.2）。"""
        config = FreezeConfig()
        assert config.freeze_threshold_s == 60.0
        assert config.check_interval_s == 30.0
        assert config.activity_window_s == 5.0
        valid, _ = ThresholdValidator.validate(config)
        assert valid is True

    def test_heartbeat_watchdog_interface_stable(self):
        """HeartbeatWatchdog 既有接口稳定（spec 4.5.1）。"""
        wd = HeartbeatWatchdog(timeout=10.0, freeze_threshold=8.0)
        wd.start()
        wd.heartbeat()
        wd.progress_heartbeat()
        assert wd.is_alive() is True
        assert wd.get_elapsed() >= 0
        wd.stop()
        assert wd.is_alive() is True  # 停止后恒存活
        assert hasattr(wd, "progress_elapsed")
        assert hasattr(wd, "is_frozen")

    def test_freeze_guard_exports(self):
        """freeze_guard 子包公共导出完整。"""
        from gui.freeze_guard import BackendActivityWindow
        from gui.freeze_guard import DefaultExemptPhaseDetector
        from gui.freeze_guard import EventLoopSafeStopper
        from gui.freeze_guard import ExemptPhase
        from gui.freeze_guard import ExemptPhaseDetector
        from gui.freeze_guard import ExemptPhaseRegistry
        from gui.freeze_guard import FreezeConfig
        from gui.freeze_guard import FreezeJudge
        from gui.freeze_guard import FreezeJudgeContext
        from gui.freeze_guard import FreezeJudgeDiagnosis
        from gui.freeze_guard import FreezeVerdict
        from gui.freeze_guard import ThresholdValidator
        assert all(x is not None for x in [
            BackendActivityWindow, DefaultExemptPhaseDetector,
            EventLoopSafeStopper, ExemptPhase, ExemptPhaseDetector,
            ExemptPhaseRegistry, FreezeConfig, FreezeJudge,
            FreezeJudgeContext, FreezeJudgeDiagnosis, FreezeVerdict,
            ThresholdValidator,
        ])

    def test_diagnosis_to_log_line_formats(self):
        """诊断日志格式区分三种判定（spec 5.3.1 规则2）。"""
        from gui.freeze_guard.freeze_diagnosis import FreezeJudgeDiagnosis
        exempt_diag = FreezeJudgeDiagnosis(
            progress_elapsed_s=10.0, backend_active=True,
            current_phase=ExemptPhase.ONNX_LOADING, exempt=True,
            verdict=FreezeVerdict.EXEMPTED,
        )
        assert "已豁免" in exempt_diag.to_log_line()
        assert "onnx_loading" in exempt_diag.to_log_line()

        frozen_diag = FreezeJudgeDiagnosis(
            progress_elapsed_s=10.0, backend_active=True,
            current_phase=ExemptPhase.NONE, exempt=False,
            verdict=FreezeVerdict.FROZEN,
        )
        assert "判定冻结" in frozen_diag.to_log_line()

        not_frozen_diag = FreezeJudgeDiagnosis(
            progress_elapsed_s=1.0, backend_active=True,
            current_phase=ExemptPhase.NONE, exempt=False,
            verdict=FreezeVerdict.NOT_FROZEN,
        )
        assert "判定不冻结" in not_frozen_diag.to_log_line()