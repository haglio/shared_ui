from __future__ import annotations

from app_support.copied import CHECK_MARK_SHOWN_MS
from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QAbstractButton

from shared_ui.icons import icon_pixmap

__all__ = ["show_the_check_mark"]


class _CheckMark(QObject):
    def __init__(self, button: QAbstractButton, color) -> None:
        super().__init__(button)
        self._button = button
        self._icon, self._text = button.icon(), button.text()
        self._back = QTimer(self, singleShot=True, interval=CHECK_MARK_SHOWN_MS)
        self._back.timeout.connect(self._put_back)
        button.setText("")
        button.setIcon(QIcon(icon_pixmap("check", button.iconSize().width(), color)))

    def show_again(self) -> None:
        self._back.start()

    def _put_back(self) -> None:
        self._back.stop()
        self._button.setIcon(self._icon)
        self._button.setText(self._text)
        self.setParent(None)
        self.deleteLater()


def show_the_check_mark(button: QAbstractButton, *, color) -> None:
    shown = button.findChild(_CheckMark) or _CheckMark(button, color)
    shown.show_again()
