"""模型限流参数模块。

为 LLM 翻译流程提供模型限流参数查询、输出 token 预算计算与批次上限计算。

口径说明：
- DEFAULT_CONTEXT_FALLBACK=128000（十进制）与 MAX_OUTPUT_TOKENS_CAP=131072（二进制 128K）
  口径分离是有意为之——前者用于 None/0 回退（确保 compute_output_token_budget(None)==64000），
  后者用于二进制对齐的硬上限封顶。
- 批次推导原则：批次输入上限不超过上下文的 1/250，输出预留 3× 输入空间。
- 批次段落数：基于批次输入上限的 70% 按 1/300 折算，且不少于 5。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

__all__ = [
    "DEFAULT_TEXT_MIN_TOKENS",
    "MAX_OUTPUT_TOKENS_CAP",
    "MIN_OUTPUT_TOKENS",
    "compute_output_token_budget",
    "get_model_limits",
    "compute_batch_token_limit",
    "compute_batch_limit_for_model",
    "ModelLimits",
]

logger = logging.getLogger(__name__)

MIN_OUTPUT_TOKENS = 1024
MAX_OUTPUT_TOKENS_CAP = 131072
DEFAULT_TEXT_MIN_TOKENS = 16384
_DEFAULT_CONTEXT_FALLBACK = 128000


@dataclass(frozen=True)
class ModelLimits:
    """模型限流参数（frozen 不可变）。

    模块导入期构造、进程内只读。七字段均为 int 类型。
    """

    context_length: int
    max_output_tokens: int
    max_rpm: int
    max_tpm: int
    max_concurrency: int
    batch_input_limit: int
    batch_max_paragraphs: int


def _make_limits(
    context: str,
    *,
    max_output_tokens: int = 8192,
    max_rpm: int = 60,  # noqa: ARG001  # 预留接口：分支内直接赋值
    max_tpm: int = 100000,  # noqa: ARG001  # 预留接口
    max_concurrency: int = 4,  # noqa: ARG001  # 预留接口
) -> ModelLimits:
    """从 context 字符串构建 ModelLimits（内部辅助函数）。"""
    ctx = _parse_context(context)
    if ctx <= 65536:
        batch_input = 200
        batch_paras = 5
        max_out = min(max_output_tokens, 4096)
        rpm, tpm, conc = 30, 50000, 2
    elif ctx <= 131072:
        batch_input = 500
        batch_paras = 10
        max_out = min(max_output_tokens, 8192)
        rpm, tpm, conc = 60, 100000, 4
    elif ctx <= 524288:
        batch_input = 1000
        batch_paras = 20
        max_out = min(max_output_tokens, 32768)
        rpm, tpm, conc = 60, 500000, 6
    else:
        batch_input = 1000
        batch_paras = 30
        max_out = min(max_output_tokens, 65536)
        rpm, tpm, conc = 60, 1000000, 8
    return ModelLimits(
        context_length=ctx,
        max_output_tokens=max_out,
        max_rpm=rpm,
        max_tpm=tpm,
        max_concurrency=conc,
        batch_input_limit=batch_input,
        batch_max_paragraphs=batch_paras,
    )


def _parse_context(context: str) -> int:
    """解析 context 字符串（如 '128K'、'1M'、'1.05M'）为整数。"""
    context = context.strip().upper()
    if context.endswith("K"):
        return int(float(context[:-1]) * 1024)
    if context.endswith("M"):
        return int(float(context[:-1]) * 1024 * 1024)
    return int(context)


_DEFAULT_LIMITS = ModelLimits(
    context_length=_DEFAULT_CONTEXT_FALLBACK,
    max_output_tokens=8192,
    max_rpm=60,
    max_tpm=100000,
    max_concurrency=4,
    batch_input_limit=500,
    batch_max_paragraphs=10,
)

MODEL_LIMITS: dict[str, ModelLimits] = {
    # DeepSeek 系列 (6)
    "deepseek-v4-pro": _make_limits("1M", max_output_tokens=65536),
    "deepseek-flash": _make_limits("1M", max_output_tokens=65536),
    "deepseek-v4-flash": _make_limits("1M", max_output_tokens=65536),
    "deepseek-v3-0324": _make_limits("64K", max_output_tokens=4096),
    "deepseek-r1-0528": _make_limits("64K", max_output_tokens=4096),
    "deepseek-v3.1-terminus": _make_limits("64K", max_output_tokens=4096),
    # GLM 系列 (18)
    "glm-5.4": _make_limits("200K", max_output_tokens=65536),
    "glm-5.3": _make_limits("200K", max_output_tokens=32768),
    "glm-5.3-flash": _make_limits("200K", max_output_tokens=32768),
    "glm-5.2": _make_limits("1M", max_output_tokens=65536),
    "glm-5.1": _make_limits("200K", max_output_tokens=32768),
    "glm-5": _make_limits("200K", max_output_tokens=32768),
    "glm-5-turbo": _make_limits("200K", max_output_tokens=32768),
    "glm-4.7": _make_limits("200K", max_output_tokens=32768),
    "glm-4.7-flash": _make_limits("200K", max_output_tokens=32768),
    "glm-4.7-flashx": _make_limits("200K", max_output_tokens=32768),
    "glm-4.6": _make_limits("200K", max_output_tokens=32768),
    "glm-4.5-air": _make_limits("128K"),
    "glm-4.5-airx": _make_limits("128K"),
    "glm-5v-turbo": _make_limits("200K", max_output_tokens=32768),
    "glm-4.6v": _make_limits("128K"),
    "glm-4.6v-fp8": _make_limits("128K"),
    "glm-4.1v-thinking": _make_limits("128K"),
    "glm-ocr": _make_limits("128K"),
    # GPT/OpenAI 系列 (17)
    "gpt-6-astra": _make_limits("1.05M", max_output_tokens=65536),
    "gpt-6-sol": _make_limits("1.05M", max_output_tokens=65536),
    "gpt-6-luna": _make_limits("1.05M", max_output_tokens=65536),
    "gpt-6.1-terra": _make_limits("1.05M", max_output_tokens=65536),
    "gpt-5.6-sol": _make_limits("1M", max_output_tokens=65536),
    "gpt-5.6-terra": _make_limits("1M", max_output_tokens=65536),
    "gpt-5.6-luna": _make_limits("1M", max_output_tokens=65536),
    "gpt-5.5-pro": _make_limits("1M", max_output_tokens=65536),
    "gpt-5.4-mini": _make_limits("512K", max_output_tokens=32768),
    "gpt-5.4-nano": _make_limits("256K", max_output_tokens=16384),
    "gpt-5.3-codex": _make_limits("1M", max_output_tokens=65536),
    "gpt-5.2-codex": _make_limits("1M", max_output_tokens=65536),
    "o3-pro": _make_limits("200K", max_output_tokens=32768),
    "gpt-4.1": _make_limits("1M", max_output_tokens=65536),
    "gpt-4.1-mini": _make_limits("512K", max_output_tokens=32768),
    "gpt-4o": ModelLimits(
        context_length=128000,
        max_output_tokens=8192,
        max_rpm=60,
        max_tpm=100000,
        max_concurrency=4,
        batch_input_limit=500,
        batch_max_paragraphs=10,
    ),
    "gpt-4o-mini": ModelLimits(
        context_length=128000,
        max_output_tokens=8192,
        max_rpm=60,
        max_tpm=100000,
        max_concurrency=4,
        batch_input_limit=500,
        batch_max_paragraphs=10,
    ),
    # Kimi 系列 (3)
    "kimi-k3.1-pro": _make_limits("1M", max_output_tokens=65536),
    "kimi-k3": _make_limits("1M", max_output_tokens=65536),
    "kimi-k2.7-code": _make_limits("256K", max_output_tokens=32768),
    # Qwen 系列 (31)
    "qwen4-max": _make_limits("1M", max_output_tokens=65536),
    "qwen3.8-flash": _make_limits("256K", max_output_tokens=32768),
    "qwen3-max": _make_limits("256K", max_output_tokens=16384),
    "qwen3.7-max": _make_limits("256K", max_output_tokens=16384),
    "qwen3.8-max": _make_limits("256K", max_output_tokens=16384),
    "qwen3.7-plus": _make_limits("1M", max_output_tokens=65536),
    "qwen-plus": _make_limits("1M", max_output_tokens=65536),
    "qwen3.6-plus-preview": _make_limits("1M", max_output_tokens=65536),
    "qwen3.5-plus": _make_limits("1M", max_output_tokens=65536),
    "qwen3.5-397b-a17b": _make_limits("256K", max_output_tokens=16384),
    "qwen3.5-122-a10b": _make_limits("128K"),
    "qwen3.5-35b-a3b": _make_limits("128K"),
    "qwen3.5-27b": _make_limits("262K", max_output_tokens=16384),
    "qwen3.5-9b": _make_limits("128K"),
    "qwen3.5-4b": _make_limits("128K"),
    "qwen3.5-2b": _make_limits("128K"),
    "qwen3.5-0.8b": _make_limits("128K"),
    "qwen-flash": _make_limits("1M", max_output_tokens=65536),
    "qwen3.6-flash": _make_limits("1M", max_output_tokens=65536),
    "qwen-turbo": _make_limits("128K"),
    "qwen-long": _make_limits("10M", max_output_tokens=131072),
    "qwen3-coder-next": _make_limits("256K", max_output_tokens=16384),
    "qwen-coder": _make_limits("128K"),
    "qwen-vl": _make_limits("128K"),
    "qwen3-vl-235b": _make_limits("128K"),
    "qwen2.5-vl-72b-instruct": _make_limits("128K"),
    "qwen-omni": _make_limits("128K"),
    "qwen2.5-omni": _make_limits("128K"),
    "qwen-math": _make_limits("128K"),
    "qwen-image-3.0": _make_limits("128K"),
    "qwen-image-3.0-pro": _make_limits("128K"),
    # LongCat 系列 (1)
    "LongCat-2.5": _make_limits("1M", max_output_tokens=65536),
}


def get_model_limits(model_name: str | None) -> ModelLimits:
    """按模型名查询限流参数。

    未登记或入参非法时返回 _DEFAULT_LIMITS。
    永不抛 KeyError、永不返回 None。
    """
    if not isinstance(model_name, str):
        logger.warning(
            "get_model_limits 入参非字符串，回退默认限流参数: %r", model_name
        )
        return _DEFAULT_LIMITS
    if model_name not in MODEL_LIMITS:
        logger.warning(
            "未登记模型 %r，回退默认限流参数", model_name
        )
        return _DEFAULT_LIMITS
    return MODEL_LIMITS[model_name]


def compute_output_token_budget(context_length: int | None) -> int:
    """计算单次翻译请求为输出预留的 token 上限。

    受 [MIN_OUTPUT_TOKENS, MAX_OUTPUT_TOKENS_CAP] 双侧夹逼。
    None、0、负数均视为无效上下文，统一回退默认预算（128000 的一半）。
    """
    if context_length is not None and context_length > 0:
        ctx = context_length
    else:
        ctx = _DEFAULT_CONTEXT_FALLBACK
    return max(MIN_OUTPUT_TOKENS, min(MAX_OUTPUT_TOKENS_CAP, ctx // 2))


def compute_batch_token_limit(context_length: int | None) -> int:
    """按上下文长度分档返回批处理输入 token 上限（通用口径）。"""
    ctx = context_length if context_length else _DEFAULT_CONTEXT_FALLBACK
    if ctx <= 32768:
        return 200
    if ctx <= 131072:
        return 500
    return 1000


def compute_batch_limit_for_model(
    model_name: str | None, context_length: int | None
) -> tuple[int, int]:
    """模型感知批次上限计算。

    返回 (batch_input_limit, batch_max_paragraphs)。
    优先复用模型表预计算值，仅在用户自定义上下文时动态推导。
    """
    limits = get_model_limits(model_name)
    if context_length is None or context_length == limits.context_length:
        return (limits.batch_input_limit, limits.batch_max_paragraphs)
    batch_input = min(context_length // 250, limits.max_output_tokens // 3)
    batch_input = max(200, min(batch_input, context_length // 2))
    max_para = max(5, int(batch_input * 0.7) // 300)
    return (batch_input, max_para)