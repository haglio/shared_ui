from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QComboBox, QStyle, QStyledItemDelegate, QStyleOptionComboBox, QToolTip

from shared_ui.app_wide_events import kept_as_they_were
from shared_ui.cut_off_dropdown_entries import name_cut_off_dropdown_entries
from shared_ui.testing import hover
from shared_ui.tooltip_shape import shaped

LONG_NAME = "Example workflow with a name far too long for the dropdown to show"


@pytest.fixture
def named(qapp):
    with kept_as_they_were(qapp):
        name_cut_off_dropdown_entries(qapp)
        yield qapp
    QToolTip.hideText()


def _dropdown(*entries: str, width: int = 120) -> QComboBox:
    dropdown = QComboBox()
    dropdown.addItems(list(entries))
    dropdown.setFixedWidth(width)
    dropdown.show()
    return dropdown


def test_hovering_a_dropdown_whose_entry_is_cut_off_shows_the_whole_entry(named):
    dropdown = _dropdown(LONG_NAME)

    hover(dropdown)

    assert QToolTip.text() == LONG_NAME
    dropdown.close()


def test_hovering_a_dropdown_whose_entry_fits_shows_nothing_of_its_own(named):
    dropdown = _dropdown("Short", width=300)

    hover(dropdown)

    assert QToolTip.text() != "Short"
    dropdown.close()


def test_hovering_a_cut_off_entry_in_the_open_list_shows_the_whole_entry(named):
    dropdown = _dropdown("Short", LONG_NAME)
    dropdown.showPopup()
    list_ = dropdown.view()
    row = list_.model().index(1, 0)
    list_.resize(120, list_.height())

    hover(list_.viewport(), list_.visualRect(row).center())

    assert QToolTip.text() == LONG_NAME
    dropdown.hidePopup()
    dropdown.close()


def test_an_icon_beside_the_entry_takes_room_from_it(named):
    dropdown = _dropdown("Medium length name", width=300)
    dropdown.setItemIcon(0, dropdown.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon))
    option = QStyleOptionComboBox()
    dropdown.initStyleOption(option)
    field = dropdown.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option,
                                            QStyle.SubControl.SC_ComboBoxEditField, dropdown)
    room_the_icon_takes = option.iconSize.width() // 2
    fits_beside_no_icon = dropdown.fontMetrics().horizontalAdvance("Medium length name") + 2
    dropdown.setFixedWidth(300 - field.width() + fits_beside_no_icon + room_the_icon_takes)

    hover(dropdown)

    assert QToolTip.text() == "Medium length name"
    dropdown.close()


def test_a_cut_off_dropdown_with_its_own_tooltip_shows_the_whole_entry_above_it(named):
    dropdown = _dropdown(LONG_NAME)
    dropdown.setToolTip("What this workflow makes")

    hover(dropdown)

    assert QToolTip.text() == shaped(f"{LONG_NAME}\nWhat this workflow makes")
    dropdown.close()


def test_a_cut_off_row_with_its_own_tooltip_shows_the_whole_entry_above_it(named):
    dropdown = _dropdown("Short", LONG_NAME)
    dropdown.setItemData(1, "What this workflow makes", Qt.ItemDataRole.ToolTipRole)
    dropdown.showPopup()
    list_ = dropdown.view()
    row = list_.model().index(1, 0)
    list_.resize(120, list_.height())

    hover(list_.viewport(), list_.visualRect(row).center())

    assert QToolTip.text() == shaped(f"{LONG_NAME}\nWhat this workflow makes")
    dropdown.hidePopup()
    dropdown.close()


def test_a_long_tooltip_under_the_whole_entry_is_still_shown_as_a_block(named):
    description = "A sample model that makes images of an invented kind, " * 3
    dropdown = _dropdown(LONG_NAME)
    dropdown.setToolTip(description)

    hover(dropdown)

    assert QToolTip.text() == shaped(f"{LONG_NAME}\n{description}")
    dropdown.close()


def test_a_cut_off_row_whose_own_tooltip_is_formatted_shows_the_whole_entry_above_it(named):
    formatted = "<p><b>Recommended.</b> What this model makes</p>"
    dropdown = _dropdown("Short", f"Sample & {LONG_NAME}")
    dropdown.setItemData(1, formatted, Qt.ItemDataRole.ToolTipRole)
    dropdown.showPopup()
    list_ = dropdown.view()
    row = list_.model().index(1, 0)
    list_.resize(120, list_.height())

    hover(list_.viewport(), list_.visualRect(row).center())

    assert QToolTip.text() == f"<p>Sample &amp; {LONG_NAME}</p>{formatted}"
    dropdown.hidePopup()
    dropdown.close()


def test_a_row_running_past_the_edge_of_a_narrow_open_list_shows_the_whole_entry(named):
    dropdown = _dropdown("Short", LONG_NAME, width=300)
    dropdown.showPopup()
    list_ = dropdown.view()
    list_.window().resize(120, list_.window().height())
    row = list_.model().index(1, 0)

    hover(list_.viewport(), QPoint(10, list_.visualRect(row).center().y()))

    assert QToolTip.text() == LONG_NAME
    dropdown.hidePopup()
    dropdown.close()


class _Indented(QStyledItemDelegate):
    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.rect.adjust(40, 0, 0, 0)


def test_a_row_cut_off_by_its_indent_in_the_open_list_shows_the_whole_entry(named):
    entry = "Medium length name"
    dropdown = _dropdown("Short", entry, width=300)
    dropdown.setItemDelegate(_Indented(dropdown))
    dropdown.showPopup()
    list_ = dropdown.view()
    row = list_.model().index(1, 0)
    fits_without_the_indent = dropdown.fontMetrics().horizontalAdvance(entry) + 30
    list_.window().resize(fits_without_the_indent + list_.window().width() - list_.viewport().width(),
                          list_.window().height())

    hover(list_.viewport(), QPoint(50, list_.visualRect(row).center().y()))

    assert QToolTip.text() == entry
    dropdown.hidePopup()
    dropdown.close()
