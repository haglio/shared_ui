from __future__ import annotations

import threading
from pathlib import Path

from app_support.work_on_this import WorkOnThis

from shared_ui.startup_watch import STUCK_AFTER_S, StartupWatch, every_threads_stack

ICON = Path("C:/made up/example/icon.ico")
EXAMPLE_APPS_CHECKOUT = WorkOnThis("Example App", Path("C:/made up/example"))


class FakeTimer:
    def __init__(self, after_s: float, then) -> None:
        self.after_s = after_s
        self.then = then
        self.canceled = False

    def cancel(self) -> None:
        self.canceled = True

    def fire(self) -> None:
        self.then()


class Watched:
    def __init__(self) -> None:
        self.timers: list[FakeTimer] = []
        self.logged: list[str] = []
        self.said: list[tuple] = []
        self.ended: list[int] = []

    def watch(self) -> StartupWatch:
        return StartupWatch("Example App", log=self.logged.append, icon=ICON, work_on_this=EXAMPLE_APPS_CHECKOUT,
                            start_timer=self._timer,
                            say=lambda title, message, *, icon, work_on_this: self.said.append(
                                (title, message, icon, work_on_this)),
                            end=self.ended.append, stacks=lambda: "Thread one: waiting on a made-up lock")

    def _timer(self, after_s: float, then) -> FakeTimer:
        self.timers.append(FakeTimer(after_s, then))
        return self.timers[-1]


def test_the_watch_gives_the_startup_thirty_seconds():
    watched = Watched()
    watched.watch()

    assert [timer.after_s for timer in watched.timers] == [STUCK_AFTER_S] == [30.0]


def test_a_startup_that_got_stuck_logs_what_every_thread_was_doing():
    watched = Watched()
    watched.watch()

    watched.timers[0].fire()

    assert len(watched.logged) == 1
    assert "Example App got stuck while starting" in watched.logged[0]
    assert "Thread one: waiting on a made-up lock" in watched.logged[0]


def test_a_startup_that_got_stuck_says_so_and_closes():
    watched = Watched()
    watched.watch()

    watched.timers[0].fire()

    assert watched.said == [("Example App",
                             "Example App got stuck while starting and closed. Please open it again.", ICON,
                             EXAMPLE_APPS_CHECKOUT)]
    assert watched.ended == [1]


def test_a_startup_that_reached_its_loading_screen_is_left_alone():
    watched = Watched()
    watch = watched.watch()

    watch.reached()
    watched.timers[0].fire()

    assert watched.timers[0].canceled
    assert (watched.logged, watched.said, watched.ended) == ([], [], [])


def test_the_real_timer_runs_on_a_thread_that_never_holds_the_process_open():
    ended = []
    watch = StartupWatch("Example App", log=lambda _said: None, icon=None,
                         say=lambda *_said, **_icon: None, end=ended.append)
    timer = watch._timer

    watch.reached()
    timer.join()

    assert timer.daemon
    assert ended == []


def test_every_threads_stack_names_each_thread_and_where_it_is():
    started, release = threading.Event(), threading.Event()

    def a_made_up_wait() -> None:
        started.set()
        release.wait()

    waiting = threading.Thread(target=a_made_up_wait, name="example-waiter")
    waiting.start()
    started.wait()
    try:
        stacks = every_threads_stack()
    finally:
        release.set()
        waiting.join()

    assert 'Thread "example-waiter"' in stacks
    assert "a_made_up_wait" in stacks
    assert f'Thread "{threading.current_thread().name}"' in stacks
