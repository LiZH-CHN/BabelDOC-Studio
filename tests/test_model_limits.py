"""单元测试 - model_limits 模块"""

import logging

import pytest

from babeldoc.translator.model_limits import (
    MAX_OUTPUT_TOKENS_CAP,
    MIN_OUTPUT_TOKENS,
    ModelLimits,
    _DEFAULT_LIMITS,
    MODEL_LIMITS,
    compute_batch_limit_for_model,
    compute_batch_token_limit,
    compute_output_token_budget,
    get_model_limits,
)


class TestGetModelLimits:
    def test_registered_model_returns_params(self):
        result = get_model_limits("gpt-4o")
        assert isinstance(result, ModelLimits)
        assert result.context_length == 128000
        assert result.max_output_tokens == 8192

    def test_unknown_model_returns_default_with_warning(self, caplog):
        with caplog.at_level(
            logging.WARNING, logger="babeldoc.translator.model_limits"
        ):
            result = get_model_limits("not-a-real-model")
        assert result is _DEFAULT_LIMITS
        assert "未登记模型" in caplog.text

    def test_none_returns_default_with_warning(self, caplog):
        with caplog.at_level(
            logging.WARNING, logger="babeldoc.translator.model_limits"
        ):
            result = get_model_limits(None)
        assert result is _DEFAULT_LIMITS
        assert "非字符串" in caplog.text

    def test_empty_string_returns_default_with_warning(self, caplog):
        with caplog.at_level(
            logging.WARNING, logger="babeldoc.translator.model_limits"
        ):
            result = get_model_limits("")
        assert result is _DEFAULT_LIMITS
        assert "未登记模型" in caplog.text

    def test_int_returns_default_with_warning(self, caplog):
        with caplog.at_level(
            logging.WARNING, logger="babeldoc.translator.model_limits"
        ):
            result = get_model_limits(123)
        assert result is _DEFAULT_LIMITS
        assert "非字符串" in caplog.text

    def test_registered_model_no_warning(self, caplog):
        with caplog.at_level(
            logging.WARNING, logger="babeldoc.translator.model_limits"
        ):
            get_model_limits("gpt-4o")
        assert caplog.text == ""


class TestComputeOutputTokenBudget:
    def test_none_returns_default_half(self):
        assert compute_output_token_budget(None) == 64000

    def test_zero_returns_default_half(self):
        assert compute_output_token_budget(0) == 64000

    def test_negative_returns_default_half(self):
        assert compute_output_token_budget(-100) == 64000

    def test_clamped_to_min(self):
        assert compute_output_token_budget(100) == MIN_OUTPUT_TOKENS

    def test_clamped_to_cap(self):
        assert compute_output_token_budget(10_000_000) == MAX_OUTPUT_TOKENS_CAP

    def test_normal_value(self):
        assert compute_output_token_budget(131072) == 65536


class TestComputeBatchTokenLimit:
    def test_small_context(self):
        assert compute_batch_token_limit(32768) == 200

    def test_medium_context(self):
        assert compute_batch_token_limit(128000) == 500

    def test_large_context(self):
        assert compute_batch_token_limit(524288) == 1000

    def test_none(self):
        assert compute_batch_token_limit(None) == 500


class TestComputeBatchLimitForModel:
    def test_table_reuse_with_none_context(self):
        bi, bp = compute_batch_limit_for_model("gpt-4o", None)
        assert (bi, bp) == (500, 10)

    def test_table_reuse_with_matching_context(self):
        limits = MODEL_LIMITS["gpt-4o"]
        bi, bp = compute_batch_limit_for_model("gpt-4o", limits.context_length)
        assert (bi, bp) == (limits.batch_input_limit, limits.batch_max_paragraphs)

    def test_custom_context_dynamic(self):
        bi, bp = compute_batch_limit_for_model("gpt-4o", 1_000_000)
        assert bi <= 4000
        assert bp >= 5

    def test_unknown_model_custom_context(self):
        bi, bp = compute_batch_limit_for_model("not-real", 1_000_000)
        assert bi <= 4000
        assert bp >= 5