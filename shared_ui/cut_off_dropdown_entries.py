from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QRect, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QStyle,
    QStyleOptionComboBox,
    QStyleOptionViewItem,
    QToolTip,
    QWidget,
)

from shared_ui.app_wide_events import on_every

__all__ = ["name_cut_off_dropdown_entries"]


def name_cut_off_dropdown_entries(app) -> None:
    on_every(QEvent.Type.ToolTip, _show_the_whole_entry, app)


def _show_the_whole_entry(watched: QObject, event: QEvent) -> bool:
    if isinstance(watched, QComboBox):
        entry, area = _cut_off_entry(watched), QRect()
    elif isinstance(watched, QWidget) and (list_ := _open_list_of(watched)) is not None:
        entry, area = _cut_off_row(list_, event.pos())
    else:
        return False
    if entry is None:
        return False
    QToolTip.showText(event.globalPos(), entry, watched, area)
    return True


def _open_list_of(viewport: QWidget) -> QAbstractItemView | None:
    list_ = viewport.parent()
    if not isinstance(list_, QAbstractItemView) or list_.viewport() is not viewport:
        return None
    holder = list_.parent()
    while holder is not None and not isinstance(holder, QComboBox):
        holder = holder.parent()
    return list_ if holder is not None and holder.view() is list_ else None


def _cut_off_row(list_: QAbstractItemView, pos) -> tuple[str | None, QRect]:
    row = list_.indexAt(pos)
    if not row.isValid() or row.data(Qt.ItemDataRole.ToolTipRole):
        return None, QRect()
    area = list_.visualRect(row)
    option = QStyleOptionViewItem()
    option.initFrom(list_)
    option.rect = area
    wanted = list_.itemDelegateForIndex(row).sizeHint(option, row).width()
    entry = str(row.data(Qt.ItemDataRole.DisplayRole) or "")
    return (entry if wanted > area.width() else None), area


def _cut_off_entry(dropdown: QComboBox) -> str | None:
    if dropdown.isEditable() or dropdown.currentIndex() < 0 or dropdown.toolTip():
        return None
    option = QStyleOptionComboBox()
    dropdown.initStyleOption(option)
    field = dropdown.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option,
                                            QStyle.SubControl.SC_ComboBoxEditField, dropdown)
    entry = dropdown.currentText()
    return entry if dropdown.fontMetrics().horizontalAdvance(entry) > _room_qt_gives(option, field) else None


def _room_qt_gives(option: QStyleOptionComboBox, field: QRect) -> int:
    # As QCommonStyle draws CE_ComboBoxLabel: the field less a pixel each side, and less an icon
    # beside the entry with four pixels after it.
    room = field.adjusted(1, 0, -1, 0).width()
    if not option.currentIcon.isNull():
        room -= option.iconSize.width() + 4
    return room
