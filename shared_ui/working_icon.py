from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QIcon, QPainter, QPixmap

from shared_ui.colors import TEXT_SECONDARY
from shared_ui.icons import draw_icon

_ONE_TURN_MS = 1000


class WorkingIcon(QVariantAnimation):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStartValue(0.0)
        self.setEndValue(360.0)
        self.setDuration(_ONE_TURN_MS)
        self.setLoopCount(-1)

    def draw(self, painter: QPainter, box: QRectF) -> None:
        painter.save()
        painter.translate(box.center())
        painter.rotate(self.currentValue())
        painter.translate(-box.center())
        draw_icon(painter, "working", TEXT_SECONDARY, size=box.width(), x=box.x(), y=box.y())
        painter.restore()

    def icon(self, size: int) -> QIcon:
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        self.draw(painter, QRectF(0, 0, size, size))
        painter.end()
        return QIcon(pixmap)
