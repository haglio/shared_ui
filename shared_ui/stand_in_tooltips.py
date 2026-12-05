from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QRect
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QAbstractButton, QToolTip

from shared_ui.app_wide_events import on_every
from shared_ui.icon_geometry import tooltip_for

__all__ = ["remember_the_stand_in_on"]

_icon_each_stand_in_replaces: dict[int, str] = {}


def remember_the_stand_in_on(pixmap: QPixmap, icon: str) -> None:
    _icon_each_stand_in_replaces[pixmap.cacheKey()] = icon
    on_every(QEvent.Type.ToolTip, _say_why_on_hover)


def _icon_missing_from(button: QAbstractButton) -> str | None:
    worn = button.icon()
    for size in worn.availableSizes():
        icon = _icon_each_stand_in_replaces.get(worn.pixmap(size, 1.0).cacheKey())
        if icon is not None:
            return icon
    return None


def _say_why_on_hover(watched: QObject, event: QEvent) -> bool:
    if not isinstance(watched, QAbstractButton):
        return False
    icon = _icon_missing_from(watched)
    if icon is None:
        return False
    QToolTip.showText(event.globalPos(), tooltip_for(icon, watched.toolTip()), watched,
                      QRect(), watched.toolTipDuration())
    return True
