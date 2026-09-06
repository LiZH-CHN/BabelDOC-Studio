"""预设模型配置供给模块"""
import json
import logging
from pathlib import Path
from typing import Any, Dict

from gui.config_manager import get_config_dir

logger = logging.getLogger(__name__)

__all__ = ["get_preset_models", "get_model_config"]

_preset_cache: Dict[str, Dict[str, Any]] | None = None
_PROJECT_ROOT = Path(__file__).parent.parent


def _load_preset_file(path: Path) -> Dict[str, Dict[str, Any]]:
    """从 JSON 文件加载预设模型配置。"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("预设模型配置解析失败: %s (%s)", path, e)
        return {}

    if not isinstance(data, dict):
        logger.warning("预设模型配置格式非法（非字典）: %s", path)
        return {}

    result: Dict[str, Dict[str, Any]] = {}
    for name, config in data.items():
        if not isinstance(config, dict):
            logger.warning("预设模型 '%s' 配置非字典，跳过", name)
            continue
        if not all(k in config for k in ("base_url", "model", "provider")):
            logger.warning(
                "预设模型 '%s' 缺少必要字段（base_url/model/provider），跳过",
                name,
            )
            continue
        result[name] = config
    return result


def get_preset_models() -> Dict[str, Dict[str, Any]]:
    """获取预设模型配置字典。

    按优先级定位配置文件：
    1. 用户配置目录下 preset_models.json
    2. 项目自带默认配置 config/preset_models.json
    两者皆缺失时返回空字典。首次调用惰性缓存，后续 O(1) 返回。
    """
    global _preset_cache
    if _preset_cache is not None:
        return _preset_cache

    _preset_cache = {}

    user_path = get_config_dir() / "preset_models.json"
    if user_path.exists():
        _preset_cache.update(_load_preset_file(user_path))

    default_path = _PROJECT_ROOT / "config" / "preset_models.json"
    if default_path.exists():
        for name, config in _load_preset_file(default_path).items():
            if name not in _preset_cache:
                _preset_cache[name] = config

    if not _preset_cache:
        logger.info("未找到预设模型配置文件，返回空字典")

    return _preset_cache


def get_model_config(name: str) -> Dict[str, Any]:
    """按名称查询单条预设模型配置。

    未命中或入参非法时返回空字典，永不抛异常。
    """
    try:
        models = get_preset_models()
        if not isinstance(name, str):
            return {}
        return models.get(name, {})
    except Exception:
        return {}