from __future__ import annotations

import winsound
from collections.abc import Iterable, Iterator
from contextlib import contextmanager

from PySide6.QtCore import QEvent, QObject, QPropertyAnimation, QRect, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPixmap, QScreen
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from shared_ui.asking import yes_or_no
from shared_ui.palette import BLACK

_FADE_MS = 200
_BLUR_DIVISOR = 16
_DIM = 0.55
_ABOVE_EVERYTHING = Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint
_WINDOWS_HE_SEES = (Qt.WindowType.Window, Qt.WindowType.Dialog)


def blurred_and_dimmed(pixmap: QPixmap, size: QSize) -> QPixmap:
    small = pixmap.scaled(max(1, size.width() // _BLUR_DIVISOR),
                          max(1, size.height() // _BLUR_DIVISOR),
                          Qt.AspectRatioMode.IgnoreAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    blurred = small.scaled(size, Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
    painter = QPainter(blurred)
    painter.fillRect(blurred.rect(), QColor(*BLACK, int(255 * _DIM)))
    painter.end()
    return blurred


class FadedBackground(QWidget):
    def __init__(self, window: QWidget, area: QRect):
        super().__init__(window, _ABOVE_EVERYTHING | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._grab = blurred_and_dimmed(_what_the_screen_shows(window, area), area.size())
        self.setGeometry(area)
        self.setWindowOpacity(0.0)
        self._fade_in = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_in.setEndValue(1.0)
        self._fade_in.setDuration(_FADE_MS)

    def showEvent(self, event):
        super().showEvent(event)
        self._fade_in.start()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.drawPixmap(self.rect(), self._grab)


def _what_the_screen_shows(window: QWidget, area: QRect) -> QPixmap:
    screen = QGuiApplication.screenAt(area.center()) or window.screen()
    origin = screen.geometry().topLeft()
    return screen.grabWindow(0, area.x() - origin.x(), area.y() - origin.y(),
                             area.width(), area.height())


@contextmanager
def hard_to_miss(window: QWidget, also: Iterable[QRect] = ()) -> Iterator[None]:
    winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    faded = [FadedBackground(window, area) for area in [*_where_the_apps_windows_are(), *also]]
    for each in faded:
        each.show()
    try:
        yield
    finally:
        for each in faded:
            each.close()


def _where_the_apps_windows_are() -> list[QRect]:
    return [shown.geometry() for shown in QApplication.topLevelWidgets()
            if shown.isVisible() and not shown.isMinimized()
            and shown.windowType() in _WINDOWS_HE_SEES]


def sure(window: QWidget, title: str, question: str, *, also: Iterable[QRect] = ()) -> bool:
    box = yes_or_no(window, title, question)
    box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    box.installEventFilter(_InTheMiddleOf(window.screen(), box))
    with hard_to_miss(window, also):
        return box.exec() == QMessageBox.StandardButton.Yes


class _InTheMiddleOf(QObject):
    def __init__(self, screen: QScreen, box: QWidget):
        super().__init__(box)
        self._screen = screen

    def eventFilter(self, box: QObject, event: QEvent) -> bool:
        if event.type() in (QEvent.Type.Show, QEvent.Type.Resize):
            placed = box.frameGeometry()
            placed.moveCenter(self._screen.availableGeometry().center())
            box.move(placed.topLeft())
        return False
