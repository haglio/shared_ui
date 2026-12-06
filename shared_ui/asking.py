from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QMessageBox, QWidget

_YES = QMessageBox.StandardButton.Yes
_NO = QMessageBox.StandardButton.No


def yes_or_no(parent: QWidget | None, title: str, question: str) -> QMessageBox:
    box = QMessageBox(QMessageBox.Icon.Question, title, question, _YES | _NO, parent)
    box.setDefaultButton(_YES)
    box.setEscapeButton(_NO)
    return box


def asked(parent: QWidget | None, title: str, question: str) -> bool:
    return QMessageBox.question(parent, title, question, _YES | _NO, _YES) == _YES


def placed_at(point: QPoint, size: QSize, area: QRect) -> QPoint:
    left = point.x() - size.width() // 2
    top = point.y() - size.height() // 2
    left = max(area.left(), min(left, area.right() + 1 - size.width()))
    top = max(area.top(), min(top, area.bottom() + 1 - size.height()))
    return QPoint(left, top)


def _screen_holding(point: QPoint, box: QWidget):
    return QGuiApplication.screenAt(point) or box.screen()


def _place(box: QWidget, point: QPoint, size: QSize) -> None:
    box.move(placed_at(point, size, _screen_holding(point, box).availableGeometry()))


class _PlacedWhenShown(QObject):
    def __init__(self, box: QWidget, point: QPoint) -> None:
        super().__init__(box)
        self._point = point
        box.installEventFilter(self)

    def eventFilter(self, box, event) -> bool:
        if event.type() == QEvent.Type.ShowToParent:
            _place(box, self._point, box.frameGeometry().size())
        return False


def asked_at(point: QPoint, over: QWidget, title: str, question: str) -> bool:
    box = yes_or_no(over, title, question)
    box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
    box.setScreen(_screen_holding(point, box))
    _place(box, point, box.sizeHint())
    _PlacedWhenShown(box, point)
    return box.exec() == _YES
