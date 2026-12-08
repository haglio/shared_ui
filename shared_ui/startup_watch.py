from __future__ import annotations

import os
import sys
import threading
import traceback
from collections.abc import Callable
from pathlib import Path

from app_support.work_on_this import WorkOnThis

from shared_ui.error_window import show_error_in_a_process_of_its_own

STUCK_AFTER_S = 30.0


def every_threads_stack() -> str:
    names = {thread.ident: thread.name for thread in threading.enumerate()}
    return "\n".join(f'Thread "{names.get(ident, ident)}":\n' + "".join(traceback.format_stack(frame))
                     for ident, frame in sys._current_frames().items())


def _daemon_timer(after_s: float, then: Callable[[], None]) -> threading.Timer:
    timer = threading.Timer(after_s, then)
    timer.daemon = True
    timer.start()
    return timer


class StartupWatch:
    def __init__(self, app: str, *, log: Callable[[str], None], icon: Path | None,
                 work_on_this: WorkOnThis | None = None,
                 start_timer=_daemon_timer, say=show_error_in_a_process_of_its_own,
                 end: Callable[[int], None] = os._exit, stacks: Callable[[], str] = every_threads_stack) -> None:
        self._app = app
        self._log = log
        self._icon = icon
        self._work_on_this = work_on_this
        self._say = say
        self._end = end
        self._stacks = stacks
        self._settled = threading.Lock()
        self._reached = False
        self._timer = start_timer(STUCK_AFTER_S, self._stuck)

    def reached(self) -> None:
        with self._settled:
            self._reached = True
        self._timer.cancel()

    def _stuck(self) -> None:
        with self._settled:
            if self._reached:
                return
        self._log(f"{self._app} got stuck while starting: it had not opened its loading screen "
                  f"{STUCK_AFTER_S:.0f} seconds after it began, so it is closing. Every thread was here:\n"
                  f"{self._stacks()}")
        self._say(self._app, f"{self._app} got stuck while starting and closed. Please open it again.",
                  icon=self._icon, work_on_this=self._work_on_this)
        self._end(1)
