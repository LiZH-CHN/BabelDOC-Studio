"""派生命名安全化：输出目录名与输出文件名。

Windows 的 Win32 路径解析只会剥掉**整条路径字符串末尾**的空格与句点，
路径**中间**组件的结尾空格/句点不会被剥掉。于是：

    out_dir = Path(r"D:\\p\\中文_A ... for all ")   # 名字末尾带空格
    out_dir.mkdir(parents=True, exist_ok=True)      # 成功，落盘名被剥成 "... for all"
    (out_dir / "x.pdf").write_bytes(b"")            # WinError 3：系统找不到指定的路径

因为拼上文件名后，带尾随空格的组件变成了中间组件，不再被剥离。
GUI 用 ``stem[:50]`` 生成目录名、pdf_creater 用 ``stem[:40]`` 生成文件名，
截断点正好落在空格上时必然触发，表现为“目录明明存在却找不到/打不开”。

本模块在命名源头清洗，保证派生命名的每个组件都是合法且字面可用的名字。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

# Win32 不能出现在路径组件中的字符：0x00-0x1F 控制字符，
# 以及尖括号、冒号、引号、斜杠、竖线、问号、星号（完整集合见下方正则）
_ILLEGAL_CHARS_RE = re.compile(r'[\x00-\x1f<>:"/\\|?*]')

# 保留设备名（不含扩展名，大小写不敏感）；加 "_" 前缀即可绕开
_RESERVED_NAMES = frozenset(
    ["CON", "PRN", "AUX", "NUL", "CLOCK$"]
    + [f"COM{i}" for i in range(1, 10)]
    + [f"LPT{i}" for i in range(1, 10)],
)


def sanitize_component(
    name: str,
    *,
    max_length: int | None = None,
    fallback: str = "output",
) -> str:
    """把派生命名清洗成合法的单个路径组件。

    处理三类问题：
    - 非法字符（含控制字符）替换为 ``_``；
    - 结尾的空格/句点一律剥掉（Win32 会静默剥掉，先剥才能保证
      字面路径与落盘路径一致）；
    - 保留设备名（CON/PRN/AUX/NUL/COM1-9/LPT1-9）加 ``_`` 前缀。

    Args:
        name: 原始名字（目录名或文件名，不含路径分隔符）。
        max_length: 截断上限。截断发生在清洗之后、剥尾随空格之前，
            避免截断点落在空格上产生尾随空格。
        fallback: 清洗后为空时使用的名字。

    Returns:
        可直接作为路径组件使用的名字。
    """
    cleaned = _ILLEGAL_CHARS_RE.sub("_", name)
    if max_length is not None and len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    cleaned = cleaned.rstrip(" .")
    if not cleaned:
        return fallback
    if cleaned.split(".", 1)[0].strip().upper() in _RESERVED_NAMES:
        cleaned = f"_{cleaned}"
    return cleaned


def ensure_usable_output_dir(path: str | Path) -> Path:
    """创建并验证输出目录：必须能以字面路径真正写入。

    只用 ``mkdir(exist_ok=True)`` 无法发现「目录名带尾随空格」这类故障：
    mkdir 会成功（Win32 剥掉尾部空格），但随后以字面路径写入文件会失败。
    这里用真实探针文件验证一次，把问题提前到翻译开始前暴露，
    而不是等翻译完几十页后在保存阶段才报 WinError 3。

    Args:
        path: 输出目录路径。

    Returns:
        可用的输出目录。

    Raises:
        ValueError: 目录无法创建或无法以字面路径写入。
    """
    directory = Path(path)
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValueError(f"无法创建输出目录 {directory}: {exc}") from exc

    # 注意：不能用 tempfile.mkstemp 做探针——它会先对 dir 做 abspath
    # 规范化，把尾随空格剥掉，从而掩盖问题。这里必须用字面路径直接写入。
    probe = directory / f".babeldoc-probe-{os.getpid()}.tmp"
    try:
        probe.write_bytes(b"\0")
    except OSError as exc:
        raise ValueError(
            f"输出目录不可用：{directory}\n{exc}\n"
            "常见原因：目录名以空格/句点结尾、含非法字符，或无写入权限。",
        ) from exc
    finally:
        try:
            probe.unlink(missing_ok=True)
        except OSError:
            pass
    return directory
