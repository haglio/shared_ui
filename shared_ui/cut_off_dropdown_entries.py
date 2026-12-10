from __future__ import annotations

import html

from PySide6.QtCore import QEvent, QObject, QRect
from PySide6.QtGui import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolTip,
    QWidget,
)

from shared_ui.app_wide_events import on_every
from shared_ui.entry_area import entry_area
from shared_ui.tooltip_shape import shaped, view_of

__all__ = ["name_cut_off_dropdown_entries"]


def name_cut_off_dropdown_entries(app) -> None:
    on_every(QEvent.Type.ToolTip, _show_the_whole_entry, app)


def _show_the_whole_entry(watched: QObject, event: QEvent) -> bool:
    if isinstance(watched, QComboBox):
        entry, own, area = _cut_off_entry(watched), watched.toolTip(), QRect()
    elif isinstance(watched, QWidget) and (list_ := _open_list_of(watched)) is not None:
        entry, own, area = _cut_off_row(list_, event.pos())
    else:
        return False
    if entry is None:
        return False
    QToolTip.showText(event.globalPos(), _named_first(entry, own), watched, area)
    return True


def _named_first(entry: str, own: str) -> str:
    if not own:
        return entry
    if Qt.mightBeRichText(own):
        return f"<p>{html.escape(entry, quote=False)}</p>{own}"
    return shaped(f"{entry}\n{own}")


def _open_list_of(viewport: QWidget) -> QAbstractItemView | None:
    list_ = view_of(viewport)
    if list_ is None:
        return None
    holder = list_.parent()
    while holder is not None and not isinstance(holder, QComboBox):
        holder = holder.parent()
    return list_ if holder is not None and holder.view() is list_ else None


def _cut_off_row(list_: QAbstractItemView, pos) -> tuple[str | None, str, QRect]:
    row = list_.indexAt(pos)
    if not row.isValid():
        return None, "", QRect()
    area = list_.visualRect(row)
    entry = str(row.data(Qt.ItemDataRole.DisplayRole) or "")
    own = str(row.data(Qt.ItemDataRole.ToolTipRole) or "")
    return (entry if _row_room(list_, row) < _row_width_of(list_, entry) else None), own, area


def _row_room(list_: QAbstractItemView, row) -> int:
    # Where the delegate puts the row's text, as far as the list's visible edge, less the
    # margin QCommonStyle leaves each side of an item's text.
    option = QStyleOptionViewItem()
    option.initFrom(list_)
    option.rect = list_.visualRect(row)
    delegate = list_.itemDelegateForIndex(row)
    if isinstance(delegate, QStyledItemDelegate):
        delegate.initStyleOption(option, row)
    style = list_.style()
    text = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, option, list_)
    right = min(text.right(), list_.viewport().rect().right())
    margin = style.pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, None, list_) + 1
    return right - text.left() + 1 - 2 * margin


def _row_width_of(list_: QAbstractItemView, entry: str) -> int:
    return list_.fontMetrics().horizontalAdvance(entry)


def _cut_off_entry(dropdown: QComboBox) -> str | None:
    if dropdown.isEditable() or dropdown.currentIndex() < 0:
        return None
    entry = dropdown.currentText()
    return entry if dropdown.fontMetrics().horizontalAdvance(entry) > entry_area(dropdown).width() else None
