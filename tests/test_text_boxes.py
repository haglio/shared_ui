from __future__ import annotations

import pytest
from app_support.threading_utils import wait_until
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
)

from shared_ui.text_boxes import typing_in_a_box


def _an_editable_dropdown() -> QComboBox:
    dropdown = QComboBox()
    dropdown.setEditable(True)
    return dropdown


@pytest.mark.parametrize(("make", "typing"), [
    (QLineEdit, True),
    (QPlainTextEdit, True),
    (QSpinBox, True),
    (_an_editable_dropdown, True),
    (QComboBox, False),
    (QPushButton, False),
])
def test_keys_are_typed_into_a_box_that_takes_text_and_into_nothing_else(qapp, make, typing):
    widget = make()
    widget.show()
    widget.activateWindow()
    widget.setFocus()
    wait_until(lambda: QApplication.focusWidget() is widget, pump=qapp.processEvents)

    assert typing_in_a_box() is typing
    widget.close()
    widget.deleteLater()
