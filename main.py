# AI生成
"""BabelDOC AI 翻译工具 - 主入口
打包入口点
"""
import logging
import logging.handlers
import os
import re
import sys
from pathlib import Path

# 确保项目根目录在路径中
PROJECT_ROOT = Path(__file__).parent.resolve()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# 设置配置文件目录（打包后也能正确找到）
if getattr(sys, 'frozen', False):
    # 打包后的环境
    os.environ['BABELDOC_CONFIG_DIR'] = str(Path(sys._MEIPASS) / 'data')
    # 冻结环境使用包内自带的 tiktoken 编码缓存（离线可用）。
    # 必须在导入 babeldoc.const 之前设置：const 用 setdefault 尊重此值。
    os.environ.setdefault(
        'TIKTOKEN_CACHE_DIR', str(Path(sys._MEIPASS) / 'tiktoken_cache')
    )
else:
    # 开发环境
    pass

# 配置日志（文件持久化 + 控制台输出，带自动轮转）
_LOG_FORMAT = '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
_LOG_LEVEL = logging.DEBUG
_MAX_LOG_BYTES = 10 * 1024 * 1024  # 10 MB
_LOG_BACKUP_COUNT = 5

try:
    from gui.config_manager import get_config_dir
    _log_dir = get_config_dir() / "logs"
    _log_dir.mkdir(parents=True, exist_ok=True)
    _log_file = _log_dir / "babeldoc.log"
except Exception:
    _log_file = PROJECT_ROOT / "babeldoc.log"

logging.basicConfig(
    level=_LOG_LEVEL,
    format=_LOG_FORMAT,
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.handlers.RotatingFileHandler(
            _log_file,
            maxBytes=_MAX_LOG_BYTES,
            backupCount=_LOG_BACKUP_COUNT,
            encoding='utf-8',
            mode='a',
        ),
    ]
)
logger = logging.getLogger('BabelDOC')


_SENSITIVE_PATTERNS = [
    (re.compile(r'((?:api[_-]?key|token|secret)\s*[=:]\s*)["\']?[^"\'\s,]+', re.IGNORECASE), r'\1***'),
    (re.compile(r'(authorization\s*:\s*Bearer\s+)[^\s,]+', re.IGNORECASE), r'\1***'),
    (re.compile(r'(https?://)[^:\s]+:[^@]+@', re.IGNORECASE), r'\1***@'),
]


def _sanitize_text(text: str) -> str:
    """遮蔽敏感字段（key/token/authorization/secret/URL userinfo）。"""
    if not text:
        return text
    for pattern, replacement in _SENSITIVE_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def global_exception_hook(exc_type, exc_value, exc_traceback):
    """全局异常钩子 - 捕获未处理异常，防止闪退"""
    if exc_type is KeyboardInterrupt:
        return
    import traceback
    error_msg = ''.join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    sanitized = _sanitize_text(error_msg)
    logger.error(f"未捕获的异常:\n{sanitized}")
    for h in logger.handlers + logging.getLogger().handlers:
        try:
            h.flush()
        except Exception:
            pass

    # 尝试显示错误对话框
    try:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.critical(
            None,
            "程序异常",
            f"发生未预期的错误:\n\n{exc_type.__name__}: {_sanitize_text(str(exc_value))}\n\n"
            f"请查看日志获取详细信息。"
        )
    except Exception:
        pass


# 安装全局异常钩子
sys.excepthook = global_exception_hook


# ============================================================
# 探针 5 加固：字体缺失预检机制
# Windows 中文环境下 simsun.ttc 缺失会导致渲染崩溃
# ============================================================

class FontManager:
    """系统字体预检与安全回退管理器"""

    # 安全字体优先级列表（Windows）
    SAFE_FONTS = [
        "C:/Windows/Fonts/msyh.ttc",      # 微软雅黑
        "C:/Windows/Fonts/msyhbd.ttc",    # 微软雅黑粗体
        "C:/Windows/Fonts/simsun.ttc",    # 宋体
        "C:/Windows/Fonts/simhei.ttf",    # 黑体
        "C:/Windows/Fonts/arial.ttf",     # Arial
    ]

    @classmethod
    def precheck(cls) -> tuple:
        """启动前预检系统字体可用性。

        Returns:
            (ok: bool, fallback_font: str, message: str)
        """
        import os
        import pathlib

        if os.name != 'nt':
            return True, "", "非 Windows 环境，跳过字体预检"

        # 检查宋体（BabelDOC 默认依赖）
        simsun = pathlib.Path("C:/Windows/Fonts/simsun.ttc")
        msyh = pathlib.Path("C:/Windows/Fonts/msyh.ttc")

        if simsun.exists():
            return True, str(simsun), "字体预检通过"

        # 宋体缺失，寻找回退字体
        for font_path in cls.SAFE_FONTS:
            if pathlib.Path(font_path).exists():
                # 强制设置环境变量，让 BabelDOC 回退
                os.environ.setdefault("BABELDOC_FALLBACK_FONT", font_path)
                msg = f"检测到字体缺失（simsun.ttc），已自动切换至安全字体: {font_path}"
                logger.warning(msg)
                return False, font_path, msg

        return False, "", "严重: 未找到任何可用中文字体，渲染可能异常"

    @classmethod
    def install_to_qapplication(cls, app):
        """将安全字体注入 QApplication 作为默认字体"""
        try:
            ok, fallback, _ = cls.precheck()
            if not ok and fallback:
                from PyQt6.QtGui import QFont
                from PyQt6.QtGui import QFontDatabase
                font_db = QFontDatabase()
                family = QFontDatabase.families(font_db)
                # 优先使用微软雅黑
                for candidate in ("Microsoft YaHei", "微软雅黑", "SimHei", "黑体"):
                    if candidate in family:
                        app.setFont(QFont(candidate))
                        return
        except Exception as e:
            logger.debug(f"字体注入失败: {e}")


def main():
    """主函数"""
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication

    # 探针 5 加固：启动前字体预检
    font_ok, fallback_font, font_msg = FontManager.precheck()
    if not font_ok:
        logger.warning(font_msg)

    logger.info("启动 BabelDOC AI 翻译工具")

    # 启用高 DPI 支持
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("BabelDOC AI 翻译工具")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("BabelDOC")

    # 探针 5 加固：注入安全字体
    if not font_ok:
        FontManager.install_to_qapplication(app)

    # 设置应用图标（如果有）
    icon_path = PROJECT_ROOT / "resources" / "icon.ico"
    if icon_path.exists():
        from PyQt6.QtGui import QIcon
        app.setWindowIcon(QIcon(str(icon_path)))

    # 在 QApplication 构造之后导入主窗口，确保 QWidget 前置不违规
    try:
        from gui.main_window import MainWindow
        window = MainWindow()
    except (ModuleNotFoundError, ImportError, SyntaxError) as e:
        import traceback as _tb
        missing = getattr(e, 'name', str(e))
        sanitized = _sanitize_text(
            ''.join(_tb.format_exception(type(e), e, e.__traceback__))
        )
        logger.error("启动期模块加载失败: %s\n%s", missing, sanitized)
        for h in logger.handlers + logging.getLogger().handlers:
            try:
                h.flush()
            except Exception:
                pass
        try:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.critical(
                None,
                "启动失败",
                f"模块加载失败: {missing}\n\n{_sanitize_text(str(e))}\n\n"
                f"请查看日志获取详细信息。"
            )
        except Exception:
            pass
        sys.exit(1)

    window.show()

    # 探针 5 加固：字体缺失时弹窗提示
    if not font_ok and fallback_font:
        try:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.information(
                window,
                "字体提示",
                f"检测到字体缺失，已自动切换至安全字体:\n{fallback_font}\n\n"
                "翻译功能可正常使用，如需恢复最佳排版请安装宋体字体。",
            )
        except Exception:
            pass

    logger.info("主窗口已显示")

    # 进程创建取证：记录新出现的 PowerShell/cmd/本程序子进程（定位弹窗来源）
    proc_watchdog = None
    try:
        from gui.proc_watchdog import ProcessWatchdog

        proc_watchdog = ProcessWatchdog(interval=1.0)
        proc_watchdog.start()
    except Exception as e:
        logger.warning("进程取证看门狗启动失败: %s", e)

    try:
        sys.exit(app.exec())
    finally:
        if proc_watchdog is not None:
            proc_watchdog.stop()


if __name__ == "__main__":
    # 冻结（PyInstaller）环境下 multiprocessing 子进程必须由此拦截引导，
    # 否则 spawn 子进程会重新执行 main() 弹出多余 GUI 窗口
    import multiprocessing

    multiprocessing.freeze_support()
    main()