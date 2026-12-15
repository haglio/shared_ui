from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QTextEdit,
)

_TEXT_BOXES = (QLineEdit, QPlainTextEdit, QTextEdit, QAbstractSpinBox)


def typing_in_a_box() -> bool:
    focus = QApplication.focusWidget()
    return isinstance(focus, _TEXT_BOXES) or (isinstance(focus, QComboBox) and focus.isEditable())
