# AI生成
"""系统通知投递模块"""
import logging

logger = logging.getLogger(__name__)

__all__ = ["send_notification", "cleanup_tray"]

_tray_icon = None


def send_notification(title: str, message: str) -> None:
    """非阻塞容错投递桌面通知。

    系统托盘不可用或任何 PyQt 异常时静默降级为日志记录。
    空标题或空消息时静默忽略。
    """
    if not title or not message:
        return

    global _tray_icon
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtWidgets import QStyle
        from PyQt6.QtWidgets import QSystemTrayIcon

        app = QApplication.instance()
        if app is None:
            logger.info("通知: %s - %s", title, message)
            return

        if _tray_icon is None:
            if not QSystemTrayIcon.isSystemTrayAvailable():
                logger.info("通知: %s - %s", title, message)
                return
            icon = app.windowIcon()
            if icon.isNull():
                icon = app.style().standardIcon(
                    QStyle.StandardPixmap.SP_MessageBoxInformation
                )
            _tray_icon = QSystemTrayIcon(icon)
            _tray_icon.setVisible(True)

        _tray_icon.showMessage(title, message)
    except Exception:
        logger.info("通知: %s - %s", title, message)


def cleanup_tray() -> None:
    """清理系统托盘图标，释放资源。

    在窗口关闭时调用，避免托盘图标残留导致僵尸进程。
    """
    global _tray_icon
    if _tray_icon is not None:
        try:
            _tray_icon.hide()
            _tray_icon.deleteLater()
        except Exception:
            pass
        finally:
            _tray_icon = None