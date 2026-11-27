"""非模态提示管理器模块

替代翻译进行中使用的阻塞式 QMessageBox，以非模态 QDialog 呈现中断性提示，
避免主线程事件循环被阻塞（spec 5.1.1 规则2/3/5、6.4）。
"""
import logging
import time
from dataclasses import dataclass

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog
from PyQt6.QtWidgets import QHBoxLayout
from PyQt6.QtWidgets import QLabel
from PyQt6.QtWidgets import QPushButton
from PyQt6.QtWidgets import QVBoxLayout

logger = logging.getLogger(__name__)


@dataclass
class NonModalDialog:
    """非模态提示数据模型（design 2.3.2）"""
    dedup_key: str
    severity: str
    dialog: QDialog
    shown_at: float


class NonModalNotifier:
    """非模态提示管理器

    - notify: 创建/更新非模态提示，调用 show()，禁止调用 exec()
    - dismiss: 按 dedup_key 关闭对应提示
    - dismiss_all: 关闭所有残留提示

    所有方法捕获 UI 异常并降级为日志，不向调用方抛出，不阻塞主线程事件循环。
    """

    def __init__(self, parent=None):
        self._parent = parent
        self._dialogs: dict[str, NonModalDialog] = {}

    def notify(self, dedup_key: str, title: str, body: str,
               severity: str = "info") -> None:
        """弹出或更新非模态提示。

        同一 dedup_key 未 dismiss 前仅更新内容不重复弹出（spec 6.4.1/2）。
        """
        try:
            existing = self._dialogs.get(dedup_key)
            if existing is not None:
                self._update_existing(existing, title, body, severity)
                return
            dialog = self._create_dialog(title, body, severity)
            dialog.show()
            self._dialogs[dedup_key] = NonModalDialog(
                dedup_key=dedup_key,
                severity=severity,
                dialog=dialog,
                shown_at=time.monotonic(),
            )
            dialog.finished.connect(
                lambda *_: self._on_dialog_finished(dedup_key)
            )
        except Exception as e:
            logger.warning("NonModalNotifier.notify('%s') 异常降级: %s",
                           dedup_key, e)

    def dismiss(self, dedup_key: str) -> None:
        """按 dedup_key 关闭对应提示（spec 6.4.2）。"""
        try:
            existing = self._dialogs.pop(dedup_key, None)
            if existing is None:
                return
            existing.dialog.close()
            existing.dialog.deleteLater()
        except Exception as e:
            logger.warning("NonModalNotifier.dismiss('%s') 异常降级: %s",
                           dedup_key, e)

    def dismiss_all(self) -> None:
        """关闭所有残留非模态提示。"""
        try:
            keys = list(self._dialogs.keys())
            for key in keys:
                self.dismiss(key)
        except Exception as e:
            logger.warning("NonModalNotifier.dismiss_all 异常降级: %s", e)

    def _create_dialog(self, title: str, body: str, severity: str) -> QDialog:
        dialog = QDialog(self._parent)
        dialog.setWindowTitle(title)
        dialog.setWindowModality(Qt.WindowModality.NonModal)
        dialog.setMinimumWidth(360)

        layout = QVBoxLayout(dialog)
        label = QLabel(body)
        label.setWordWrap(True)
        layout.addWidget(label)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        close_btn = QPushButton("确定")
        close_btn.clicked.connect(dialog.accept)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)
        return dialog

    def _update_existing(self, existing: NonModalDialog, title: str,
                         body: str, severity: str) -> None:
        existing.severity = severity
        existing.shown_at = time.monotonic()
        existing.dialog.setWindowTitle(title)
        for child in existing.dialog.findChildren(QLabel):
            child.setText(body)
            break

    def _on_dialog_finished(self, dedup_key: str) -> None:
        try:
            self._dialogs.pop(dedup_key, None)
        except Exception:
            pass