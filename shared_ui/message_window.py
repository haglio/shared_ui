from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

from app_support.win32 import stack_just_above
from PySide6.QtCore import QRect, Qt, QTimer

from shared_ui.message_label import MessageLabel
from shared_ui.message_shape import INFO, MESSAGE_TOP_MARGIN, time_to_read_ms

FOLLOW_EVERY_MS = 150


@dataclass(frozen=True)
class _Staying:
    funestra: QRect
    text: str
    kind: str
    mark: str
    funestras_window: int | None


class MessageWindow(MessageLabel):
    def __init__(self, *, stack: Callable[[int, int], bool] = stack_just_above) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._stack = stack
        self._funestras_window: int | None = None
        self._follow = QTimer(self, objectName="follow")
        self._follow.setInterval(FOLLOW_EVERY_MS)
        self._follow.timeout.connect(self._sit_on_the_funestra)
        self._reading_time = QTimer(self, objectName="once read")
        self._reading_time.setSingleShot(True)
        self._reading_time.timeout.connect(self._give_way)
        self._kept_up: _Staying | None = None

    def stay_above(self, funestras_window: int | None) -> None:
        self._funestras_window = funestras_window or None

    def say_over(self, funestra: QRect, text: str, *, kind: str = INFO, mark: str = "") -> None:
        self.say(text, kind=kind, mark=mark)
        self._place_over(funestra)
        self.show()
        self._sit_on_the_funestra()
        self._follow.start()

    def flash_over(self, funestra: QRect, text: str, *, kind: str = INFO, mark: str = "") -> None:
        self.say_over(funestra, text, kind=kind, mark=mark)
        self._reading_time.start(time_to_read_ms(text))

    def stay_over(self, funestra: QRect, text: str, *, kind: str = INFO, mark: str = "") -> None:
        if not text:
            self._kept_up = None
            if not self._reading_time.isActive():
                self.hide()
            return
        self._reading_time.stop()
        self._kept_up = _Staying(funestra, text, kind, mark, self._funestras_window)
        self.say_over(funestra, text, kind=kind, mark=mark)

    def _give_way(self) -> None:
        staying = self._kept_up
        if staying is None:
            self.hide()
            return
        self.stay_above(staying.funestras_window)
        self.say_over(staying.funestra, staying.text, kind=staying.kind, mark=staying.mark)

    def reposition_over(self, funestra: QRect) -> None:
        if self._kept_up is not None:
            self._kept_up = replace(self._kept_up, funestra=funestra)
        self._place_over(funestra)

    def _place_over(self, funestra: QRect) -> None:
        self.fit_into(funestra.width() - 2 * MESSAGE_TOP_MARGIN)
        self.move(funestra.x() + max(0, (funestra.width() - self.width()) // 2),
                  funestra.y() + MESSAGE_TOP_MARGIN)

    def shutdown(self) -> None:
        self._follow.stop()
        self._reading_time.stop()
        self.hide()
        self.deleteLater()

    def _sit_on_the_funestra(self) -> None:
        if not self.isVisible():
            self._follow.stop()
        elif self._funestras_window is not None:
            self._stack(int(self.winId()), self._funestras_window)
