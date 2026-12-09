from __future__ import annotations

import logging
import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from app_support import loading_screen
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QVBoxLayout

from shared_ui.foreground import bring_to_front
from shared_ui.loading_handover import TakingOver
from shared_ui.loading_panel import LoadingPanel, render
from shared_ui.loading_relay import after_the_step, dressed_panel, work_done_before_each
from shared_ui.preview import Preview
from shared_ui.preview_icon import app_icon

CANCELING = "Canceling..."


@dataclass(frozen=True)
class LoadingWindowSpec:
    caption: str
    wordmark: str
    icon: Path | None
    preview: Preview | None
    steps: Sequence[str | tuple[str, float]]
    cancel_hint: str = ""


class LoadingWindow(QDialog):
    canceled = Signal()

    def __init__(self, **window) -> None:
        super().__init__()
        spec = LoadingWindowSpec(**window)
        self.setWindowTitle(spec.caption)
        if spec.icon is not None:
            self.setWindowIcon(app_icon(spec.icon, spec.preview))
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self._done_before = work_done_before_each(spec.steps)
        self._canceling = False
        self._taking_over = TakingOver.from_the_launcher()
        self._opening = dressed_panel(
            wordmark=spec.wordmark, icon=spec.icon, preview=spec.preview,
            status=next(iter(self._done_before)), fraction=0.0, hint=spec.cancel_hint)
        self._panel = replace(self._opening, fraction=self._taking_over.carried(0.0))
        self._drawing = QLabel(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._drawing)
        self._show_the_panel()
        if (at := self._taking_over.panel_for((self.width(), self.height()))) is not None:
            self.move(*at)

    @property
    def panel(self) -> LoadingPanel:
        return self._panel

    def setVisible(self, visible: bool) -> None:  # noqa: N802 - Qt's name
        super().setVisible(visible)
        if visible:
            bring_to_front(self)
            QTimer.singleShot(0, self._up)

    def say(self, step: str) -> None:
        if self._canceling:
            return
        self._panel = after_the_step(self._panel, step, self._done_before,
                                     self._taking_over.carried)
        self._show_the_panel()

    def _up(self) -> None:
        self._taking_over.done(self._opening)

    def reject(self) -> None:
        self._canceling = True
        self._panel = replace(self._panel, status=CANCELING, hint="")
        self._show_the_panel()
        self.canceled.emit()

    def _show_the_panel(self) -> None:
        image = render(self._panel)
        qimage = QImage(
            image.tobytes(), image.width, image.height, 3 * image.width,
            QImage.Format.Format_RGB888,
        )
        self._drawing.setPixmap(QPixmap.fromImage(qimage))
        self.setFixedSize(image.width, image.height)


class LoadingCanceled(BaseException):
    pass


class Loading:
    def __init__(self, app: QApplication, logger: logging.Logger,
                 window: LoadingWindow | None) -> None:
        self._app = app
        self._logger = logger
        self._window = window
        self._canceled = False
        if window is not None:
            window.canceled.connect(self._cancel)

    @classmethod
    def at_the_click(cls, app: QApplication, logger: logging.Logger,
                     open_window: Callable[[], LoadingWindow]) -> Loading:
        clicked = loading_screen.meeting_place(os.environ) is not None
        return cls(app, logger, open_window() if clicked else None)

    def _cancel(self) -> None:
        self._canceled = True

    def say(self, step: str) -> None:
        if self._window is None:
            self._logger.info("Boot: %s", step)
        else:
            self._window.say(step)
        self.stop_if_canceled()

    def stop_if_canceled(self) -> None:
        self._app.processEvents()
        if self._canceled:
            raise LoadingCanceled

    def done(self) -> None:
        if self._window is not None:
            self._window.accept()
            self._app.processEvents()
