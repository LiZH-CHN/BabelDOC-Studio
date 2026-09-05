"""单元测试 - API 调用容错组件（spec 5.1/5.2/5.3/5.4）

覆盖 ErrorCategory/DefaultErrorClassifier/CredentialSanitizer/
RetryPolicy/CircuitBreakPolicy/ResiliencePolicyFactory/
CancellationToken/ResilienceExecutor（spec 11.1/11.2/11.4）。
"""

import pytest

from gui.resilience.credential_sanitizer import CredentialSanitizer
from gui.resilience.diagnosis import (
    ErrorCategory, ResilienceConfig, StructuredErrorDiagnosis,
    TranslatedFailure, TranslationCancelled, PolicyDecision,
)
from gui.resilience.error_classifier import DefaultErrorClassifier
from gui.resilience.policies import RetryPolicy, CircuitBreakPolicy
from gui.resilience.policy_factory import ResiliencePolicyFactory
from gui.resilience.cancellation import CancellationToken
from gui.resilience.executor import ResilienceExecutor


class FakeAPIError(Exception):
    def __init__(self, msg, status_code=None):
        super().__init__(msg)
        self.status_code = status_code


# ============================================================
# CredentialSanitizer 单元测试
# ============================================================

class TestCredentialSanitizer:
    def test_sanitize_sk_key(self):
        text = "auth failed with sk-abcdefghijklmnopqrstuvwxyz123456"
        out = CredentialSanitizer.sanitize(text)
        assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in out
        assert "sk-ab" in out

    def test_sanitize_bearer(self):
        text = "header Bearer abcdefghijklmnopqrstuvwxyz123456"
        out = CredentialSanitizer.sanitize(text)
        assert "Bearer abcdefghijklmnopqrstuvwxyz123456" not in out

    def test_sanitize_url_userinfo(self):
        text = "https://user:secretpass@api.example.com/v1"
        out = CredentialSanitizer.sanitize(text)
        assert "secretpass" not in out
        assert "api.example.com" in out

    def test_sanitize_idempotent(self):
        text = "sk-abcdefghijklmnopqrstuvwxyz123456 token"
        once = CredentialSanitizer.sanitize(text)
        twice = CredentialSanitizer.sanitize(once)
        assert once == twice

    def test_sanitize_empty(self):
        assert CredentialSanitizer.sanitize("") == ""
        assert CredentialSanitizer.sanitize(None) is None


# ============================================================
# StructuredErrorDiagnosis 单元测试
# ============================================================

class TestStructuredErrorDiagnosis:
    def _make(self, msg="x"):
        return StructuredErrorDiagnosis(
            category=ErrorCategory.NETWORK,
            root_cause_type="ConnErr",
            root_cause_message=msg,
            top_level_type="TopErr",
            top_level_message=msg,
            suggestion="重试",
            retryable=True,
            retries_attempted=1,
        )

    def test_to_summary_short(self):
        d = self._make("short")
        assert "network" in d.to_summary(200)
        assert "重试" in d.to_summary(200)

    def test_to_summary_truncation(self):
        d = self._make("x" * 300)
        out = d.to_summary(max_len=50)
        assert len(out) >= 50
        assert "(已截断)" in out


# ============================================================
# DefaultErrorClassifier 单元测试（spec 5.1.1 规则2 a-g）
# ============================================================

class TestDefaultErrorClassifier:
    def _classify(self, exc, retries=0):
        return DefaultErrorClassifier().classify(exc, retries)

    def test_rate_limit(self):
        d = self._classify(FakeAPIError("rate limited", 429))
        assert d.category == ErrorCategory.RATE_LIMIT
        assert d.retryable is True

    def test_auth_failure(self):
        d = self._classify(FakeAPIError("unauthorized", 401))
        assert d.category == ErrorCategory.AUTH_FAILURE
        assert d.retryable is False

    def test_model_not_found(self):
        d = self._classify(FakeAPIError("model not found", 404))
        assert d.category == ErrorCategory.MODEL_NOT_FOUND
        assert d.retryable is False

    def test_timeout(self):
        d = self._classify(TimeoutError("request timed out"))
        assert d.category == ErrorCategory.TIMEOUT
        assert d.retryable is True

    def test_network(self):
        d = self._classify(ConnectionError("connection reset"))
        assert d.category == ErrorCategory.NETWORK
        assert d.retryable is True

    def test_quota_exhausted(self):
        d = self._classify(FakeAPIError("billing quota exceeded", 402))
        assert d.category == ErrorCategory.QUOTA_EXHAUSTED
        assert d.retryable is False

    def test_unknown(self):
        d = self._classify(ValueError("weird error"))
        assert d.category == ErrorCategory.UNKNOWN
        assert d.retryable is False

    def test_chain_cause_preserved(self):
        root = RuntimeError("connection reset by peer")
        top = ValueError("translate failed")
        top.__cause__ = root
        d = self._classify(top, 0)
        assert d.root_cause_type == "RuntimeError"
        assert "connection reset" in d.root_cause_message
        assert d.top_level_type == "ValueError"
        assert d.category == ErrorCategory.NETWORK

    def test_no_chain_root_fallback_to_top(self):
        exc = ValueError("standalone")
        d = self._classify(exc, 0)
        assert d.root_cause_type == "ValueError"
        assert d.top_level_type == "ValueError"

    def test_credentials_sanitized(self):
        exc = FakeAPIError("key=sk-abcdefghijklmnopqrstuvwxyz123456")
        d = self._classify(exc, 0)
        assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in d.root_cause_message
        assert "sk-ab" in d.root_cause_message

    def test_suggestion_not_empty(self):
        for exc in [FakeAPIError("x", 429), FakeAPIError("x", 401),
                    TimeoutError("x"), ValueError("x")]:
            d = self._classify(exc, 0)
            assert d.suggestion

    def test_retries_recorded(self):
        d = self._classify(TimeoutError("x"), 3)
        assert d.retries_attempted == 3


# ============================================================
# RetryPolicy 单元测试
# ============================================================

class TestRetryPolicy:
    def _policy(self, max_retries=3, max_delay=30.0):
        return RetryPolicy(ResilienceConfig(
            max_retries=max_retries, max_delay=max_delay,
        ))

    def _diag(self, retryable=True):
        return StructuredErrorDiagnosis(
            category=ErrorCategory.NETWORK if retryable else ErrorCategory.AUTH_FAILURE,
            root_cause_type="x", root_cause_message="x",
            top_level_type="x", top_level_message="x",
            suggestion="x", retryable=retryable, retries_attempted=0,
        )

    def test_retryable_within_limit(self):
        p = self._policy()
        d = self._diag(True)
        assert p.decide(d, 0, False).action == "retry"
        assert p.decide(d, 2, False).action == "retry"

    def test_retryable_exhausted(self):
        p = self._policy(max_retries=2)
        d = self._diag(True)
        assert p.decide(d, 2, False).action == "degrade"

    def test_permanent_error_degrades(self):
        p = self._policy()
        d = self._diag(False)
        assert p.decide(d, 0, False).action == "degrade"

    def test_delay_capped_by_max(self):
        p = self._policy(max_retries=100, max_delay=5.0)
        d = self._diag(True)
        assert p.decide(d, 10, False).delay_seconds == 5.0

    def test_idempotent(self):
        p = self._policy()
        d = self._diag(True)
        a = p.decide(d, 0, False)
        b = p.decide(d, 0, False)
        assert a.action == b.action
        assert a.delay_seconds == b.delay_seconds


# ============================================================
# CircuitBreakPolicy 单元测试
# ============================================================

class TestCircuitBreakPolicy:
    def _policy(self):
        return CircuitBreakPolicy(
            ResilienceConfig(), "fallback-model", "url2", "key2",
        )

    def _diag(self):
        return StructuredErrorDiagnosis(
            category=ErrorCategory.AUTH_FAILURE,
            root_cause_type="x", root_cause_message="x",
            top_level_type="x", top_level_message="x",
            suggestion="x", retryable=False, retries_attempted=0,
        )

    def test_switch_once(self):
        p = self._policy()
        d = self._diag()
        assert p.decide(d, 0, False).action == "switch_model"
        assert p.decide(d, 0, True).action == "degrade"

    def test_switch_count_monotonic(self):
        p = self._policy()
        d = self._diag()
        p.decide(d, 0, False)
        p.decide(d, 0, False)
        assert p._switch_count == 1

    def test_no_fallback_raises(self):
        with pytest.raises(ValueError):
            CircuitBreakPolicy(ResilienceConfig(), "")


# ============================================================
# ResiliencePolicyFactory 单元测试
# ============================================================

class TestResiliencePolicyFactory:
    def _opts(self, fallback=""):
        from gui.translator_backend import TranslationOptions
        return TranslationOptions(fallback_model=fallback)

    def test_no_fallback_returns_none(self):
        retry, circuit = ResiliencePolicyFactory.create(self._opts(""))
        assert isinstance(retry, RetryPolicy)
        assert circuit is None

    def test_with_fallback_returns_circuit(self):
        retry, circuit = ResiliencePolicyFactory.create(
            self._opts("backup-model")
        )
        assert isinstance(retry, RetryPolicy)
        assert isinstance(circuit, CircuitBreakPolicy)
        assert circuit.fallback_model == "backup-model"


# ============================================================
# CancellationToken 单元测试
# ============================================================

class TestCancellationToken:
    def test_not_cancelled(self):
        t = CancellationToken(lambda: False)
        assert t.is_cancelled() is False

    def test_cancelled(self):
        t = CancellationToken(lambda: True)
        assert t.is_cancelled() is True

    def test_wait_completes(self, monkeypatch):
        slept = []
        monkeypatch.setattr(
            "gui.resilience.cancellation.time.sleep", lambda s: slept.append(s)
        )
        t = CancellationToken(lambda: False)
        assert t.wait_cancellable(0.3, step=0.1) is False
        assert len(slept) >= 2

    def test_wait_cancelled_during(self, monkeypatch):
        monkeypatch.setattr(
            "gui.resilience.cancellation.time.sleep", lambda s: None
        )
        flags = [False, True]
        idx = [0]
        def probe():
            v = flags[min(idx[0], len(flags) - 1)]
            idx[0] += 1
            return v
        t = CancellationToken(probe)
        assert t.wait_cancellable(1.0, step=0.1) is True

    def test_wait_zero_seconds(self):
        t = CancellationToken(lambda: False)
        assert t.wait_cancellable(0) is False

    def test_probe_exception_safe(self):
        def boom():
            raise RuntimeError("boom")
        t = CancellationToken(boom)
        assert t.is_cancelled() is False


# ============================================================
# ResilienceExecutor 单元测试（状态机各分支）
# ============================================================

class FakeEmitter:
    def __init__(self):
        self.retries = []
        self.degrades = []
        self.diagnoses = []
        self.circuit_breaks = []
        self.resumed = False

    def emit_retry(self, a, d, s):
        self.retries.append((a, d, s))

    def emit_degrade(self, d):
        self.degrades.append(d)

    def emit_diagnosis_log(self, d):
        self.diagnoses.append(d)

    def emit_circuit_break(self, o, n, r):
        self.circuit_breaks.append((o, n, r))

    def emit_circuit_break_resumed(self):
        self.resumed = True


class FakeCancelToken:
    def __init__(self, cancelled=False, wait_returns=None):
        self._cancelled = cancelled
        self._wait_returns = wait_returns

    def is_cancelled(self):
        return self._cancelled

    def wait_cancellable(self, seconds, step=0.1):
        if self._wait_returns is not None:
            return self._wait_returns
        return self._cancelled


def _make_executor(
    config=None, cancel_token=None, circuit=None,
    model_switcher=None,
):
    if config is None:
        config = ResilienceConfig(max_retries=3, base_delay=0.01,
                                  max_delay=0.05, cancel_step=0.01)
    if cancel_token is None:
        cancel_token = FakeCancelToken()
    emitter = FakeEmitter()
    executor = ResilienceExecutor(
        classifier=DefaultErrorClassifier(),
        retry_policy=RetryPolicy(config),
        circuit_policy=circuit,
        cancel_token=cancel_token,
        emitter=emitter,
        config=config,
        model_switcher=model_switcher,
    )
    return executor, emitter


class TestResilienceExecutor:
    def test_success(self):
        exe, em = _make_executor()
        result, diag = exe.execute(lambda t, r: "译文", "text", None, {})
        assert result == "译文"
        assert diag is None

    def test_retry_then_success(self):
        calls = []

        def flaky(text, rlp):
            calls.append(len(calls))
            if len(calls) < 2:
                raise ConnectionError("network down")
            return "译文"

        exe, em = _make_executor()
        result, diag = exe.execute(flaky, "text", None, {})
        assert result == "译文"
        assert len(calls) == 2
        assert len(em.retries) == 1

    def test_permanent_error_degrades(self):
        def auth_fail(text, rlp):
            raise FakeAPIError("unauthorized", 401)

        exe, em = _make_executor()
        result, diag = exe.execute(auth_fail, "text", None, {})
        assert result is None
        assert diag.category == ErrorCategory.AUTH_FAILURE
        assert len(em.degrades) == 1

    def test_retry_exhausted_degrades(self):
        def always_fail(text, rlp):
            raise ConnectionError("network down")

        config = ResilienceConfig(
            max_retries=2, base_delay=0.01, max_delay=0.05, cancel_step=0.01
        )
        exe, em = _make_executor(config=config)
        result, diag = exe.execute(always_fail, "text", None, {})
        assert result is None
        assert diag.retries_attempted == 2
        assert len(em.degrades) == 1

    def test_cancel_before_call(self):
        token = FakeCancelToken(cancelled=True)
        exe, em = _make_executor(cancel_token=token)
        with pytest.raises(TranslationCancelled):
            exe.execute(lambda t, r: "x", "text", None, {})

    def test_cancel_during_backoff(self):
        def always_fail(text, rlp):
            raise ConnectionError("network down")

        token = FakeCancelToken(wait_returns=True)
        exe, em = _make_executor(cancel_token=token)
        with pytest.raises(TranslationCancelled):
            exe.execute(always_fail, "text", None, {})

    def test_circuit_break_switches(self):
        def main_fail(text, rlp):
            raise FakeAPIError("server error", 500)

        config = ResilienceConfig(
            max_retries=0, base_delay=0.01, max_delay=0.05, cancel_step=0.01
        )
        circuit = CircuitBreakPolicy(
            config, "fallback-model", "url2", "key2"
        )
        switched = []

        def switcher(m, u, k):
            switched.append((m, u, k))

        exe, em = _make_executor(
            config=config, circuit=circuit, model_switcher=switcher
        )
        result, diag = exe.execute(
            main_fail, "text", None, {"model": "main"}
        )
        assert len(switched) == 1
        assert switched[0][0] == "fallback-model"
        assert len(em.circuit_breaks) == 1
        assert em.resumed is True


# ============================================================
# 回归测试（spec 11.4）
# ============================================================

class TestRegression:
    def test_translation_options_defaults(self):
        from gui.translator_backend import TranslationOptions
        opts = TranslationOptions()
        assert opts.max_retries == 3
        assert opts.retry_base_delay == 2.0
        assert opts.retry_max_delay == 30.0
        assert opts.fallback_model == ""

    def test_worker_has_twelve_signals(self):
        from PyQt6.QtCore import pyqtSignal
        from gui.translation_worker import TranslationWorker
        signal_names = [
            "progress_updated", "stage_changed", "log_message",
            "token_updated", "time_updated", "term_replaced",
            "heartbeat", "retry_happened", "network_paused",
            "network_resumed", "finished_success", "finished_error",
        ]
        for name in signal_names:
            attr = getattr(TranslationWorker, name, None)
            assert attr is not None, f"缺失信号 {name}"

    def test_config_without_resilience_keys(self):
        from gui.translation_worker import TranslationWorker
        worker = TranslationWorker.__new__(TranslationWorker)
        opts = worker._config_to_options({"api_key": "k"})
        assert opts.max_retries == 3
        assert opts.fallback_model == ""