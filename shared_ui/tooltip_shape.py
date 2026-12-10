"""Long tooltips as a block of lines: Qt wraps a plain tooltip only once it would
run wider than the whole screen."""
from __future__ import annotations

import html
import textwrap

from PySide6.QtCore import QEvent, QObject, QRect
from PySide6.QtGui import Qt
from PySide6.QtWidgets import QAbstractItemView, QToolTip, QWidget

from shared_ui.app_wide_events import on_every
from shared_ui.palette import WHITE, as_hex

__all__ = ["LONGEST_LINE", "shape_long_tooltips", "shaped", "view_of"]

LONGEST_LINE = 80


def shaped(text: str, *, lead: str = "") -> str:
    if not lead and (len(text) <= LONGEST_LINE or Qt.mightBeRichText(text)):
        return text
    whole = f"{lead} {text}" if lead else text
    lines = "\n".join(textwrap.fill(part, LONGEST_LINE) for part in whole.split("\n"))
    block = html.escape(lines, quote=False)
    if lead:
        bold = html.escape(lead, quote=False)
        block = f'<b style="color:{as_hex(WHITE)}">{bold}</b>' + block[len(bold):]
    return '<p style="white-space:pre">' + block + "</p>"


def _show_a_long_tooltip_as_a_block(watched: QObject, event: QEvent) -> bool:
    if not isinstance(watched, QWidget):
        return False
    text, area = _tooltip_under(watched, event.pos())
    block = shaped(text)
    if block == text:
        return False
    QToolTip.showText(event.globalPos(), block, watched, area)
    return True


def shape_long_tooltips(app) -> None:
    on_every(QEvent.Type.ToolTip, _show_a_long_tooltip_as_a_block, app)


def view_of(viewport: QWidget) -> QAbstractItemView | None:
    view = viewport.parent()
    return view if isinstance(view, QAbstractItemView) and view.viewport() is viewport else None


def _tooltip_under(widget: QWidget, pos) -> tuple[str, QRect]:
    if (view := view_of(widget)) is not None:
        index = view.indexAt(pos)
        if not index.isValid():
            return "", QRect()
        return str(index.data(Qt.ItemDataRole.ToolTipRole) or ""), view.visualRect(index)
    return widget.toolTip(), QRect()
