from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QStyle, QStyleOptionComboBox

from shared_ui.entry_area import entry_area


def _field(dropdown: QComboBox):
    option = QStyleOptionComboBox()
    dropdown.initStyleOption(option)
    return dropdown.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option,
                                           QStyle.SubControl.SC_ComboBoxEditField, dropdown)


def test_a_dropdowns_entry_is_drawn_a_pixel_inside_each_side_of_its_field(qapp):
    dropdown = QComboBox()
    dropdown.addItem("Entry")
    dropdown.setFixedWidth(200)

    assert entry_area(dropdown) == _field(dropdown).adjusted(1, 0, -1, 0)


def test_an_icon_beside_the_entry_moves_the_entry_past_it(qapp):
    dropdown = QComboBox()
    dropdown.addItem(dropdown.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon), "Entry")
    dropdown.setFixedWidth(200)

    icon_and_gap = dropdown.iconSize().width() + 4
    assert entry_area(dropdown) == _field(dropdown).adjusted(1 + icon_and_gap, 0, -1, 0)
