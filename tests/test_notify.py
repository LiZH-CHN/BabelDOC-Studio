"""单元测试 - gui.notify 模块"""

import pytest

from gui.notify import send_notification


class TestSendNotification:
    def test_empty_title_ignored(self):
        send_notification("", "message")

    def test_empty_message_ignored(self):
        send_notification("title", "")

    def test_both_empty_ignored(self):
        send_notification("", "")

    def test_no_qapp_degrades_gracefully(self, monkeypatch):
        from PyQt6.QtWidgets import QApplication
        monkeypatch.setattr(QApplication, "instance", staticmethod(lambda: None))
        send_notification("title", "message")

    def test_tray_unavailable_degrades(self, monkeypatch):
        from PyQt6.QtWidgets import QApplication, QSystemTrayIcon
        monkeypatch.setattr(QApplication, "instance", staticmethod(lambda: "fake_app"))
        monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))
        import gui.notify
        monkeypatch.setattr(gui.notify, "_tray_icon", None)
        send_notification("title", "message")

    def test_exception_degrades_to_log(self, monkeypatch):
        from PyQt6.QtWidgets import QApplication, QSystemTrayIcon
        monkeypatch.setattr(QApplication, "instance", staticmethod(lambda: "fake_app"))
        monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
        monkeypatch.setattr(QSystemTrayIcon, "__init__", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("boom")))
        import gui.notify
        monkeypatch.setattr(gui.notify, "_tray_icon", None)
        send_notification("title", "message")