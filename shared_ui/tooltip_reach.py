"""Qt shows a tooltip only over the active window unless that window is marked to
always show them."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

from shared_ui.app_wide_events import when_a_window_shows
from shared_ui.cut_off_dropdown_entries import name_cut_off_dropdown_entries
from shared_ui.tooltip_shape import shape_long_tooltips

__all__ = ["dress_tooltips"]


def _always_show_tooltips(window: QWidget) -> None:
    window.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)


def dress_tooltips(app) -> None:
    shape_long_tooltips(app)
    name_cut_off_dropdown_entries(app)
    when_a_window_shows(_always_show_tooltips, app)
