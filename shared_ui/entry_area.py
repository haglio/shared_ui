from __future__ import annotations

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QComboBox, QStyle, QStyleOptionComboBox

__all__ = ["entry_area"]


def entry_area(dropdown: QComboBox) -> QRect:
    # As QCommonStyle draws CE_ComboBoxLabel: the edit field less a pixel each side, and less
    # an icon beside the entry with four pixels after it.
    option = QStyleOptionComboBox()
    dropdown.initStyleOption(option)
    field = dropdown.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option,
                                            QStyle.SubControl.SC_ComboBoxEditField, dropdown)
    area = field.adjusted(1, 0, -1, 0)
    if not option.currentIcon.isNull():
        area.setLeft(area.left() + option.iconSize.width() + 4)
    return area
