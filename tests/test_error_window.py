from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from app_support.copyable_alert import APP_ICON, MESSAGE, TITLE
from app_support.work_on_this import WorkOnThis

from shared_ui import error_window
from shared_ui.error_window import show_error_in_a_process_of_its_own

ICON = Path("C:/made up/example/icon.ico")
EXAMPLE_APPS_CHECKOUT = WorkOnThis("Example App", Path("C:/made up/example"), "Example App's log")


class FakePopen:
    def __init__(self, *, refuse_breakaway: bool = False) -> None:
        self.started: list[tuple[list[str], dict, int]] = []
        self.refuse_breakaway = refuse_breakaway

    def __call__(self, command: list[str], *, env: dict, creationflags: int) -> None:
        if self.refuse_breakaway and creationflags & subprocess.CREATE_BREAKAWAY_FROM_JOB:
            raise PermissionError("the job does not let its processes break away")
        self.started.append((command, env, creationflags))


def test_the_error_window_runs_in_a_process_of_its_own_that_outlives_the_one_that_asked():
    popen = FakePopen()

    show_error_in_a_process_of_its_own("Example App", "Example App stopped.", icon=ICON, popen=popen)

    (command, env, flags), = popen.started
    assert command[1:] == ["-m", "shared_ui.error_window"]
    assert Path(command[0]).parent == Path(sys.executable).parent
    assert (env[TITLE], env[MESSAGE], env[APP_ICON]) == ("Example App", "Example App stopped.", str(ICON))
    assert env["PYTHONPATH"].split(os.pathsep) == [path for path in sys.path if path]
    assert flags & subprocess.CREATE_BREAKAWAY_FROM_JOB
    assert flags & subprocess.CREATE_NO_WINDOW


def test_a_job_that_holds_its_processes_still_gets_the_window_from_a_process_inside_it():
    popen = FakePopen(refuse_breakaway=True)

    show_error_in_a_process_of_its_own("Example App", "Example App stopped.", icon=None, popen=popen)

    (_command, env, flags), = popen.started
    assert not flags & subprocess.CREATE_BREAKAWAY_FROM_JOB
    assert APP_ICON not in env


def test_the_process_of_its_own_shows_what_it_was_handed():
    shown = []

    def show(title, message, *, icon, work_on_this):
        shown.append((title, message, icon, work_on_this and work_on_this.link(title, message)))

    for work_on_this in (EXAMPLE_APPS_CHECKOUT, None):
        popen = FakePopen()
        show_error_in_a_process_of_its_own("Example App", "Example App stopped.", icon=ICON,
                                           work_on_this=work_on_this, popen=popen)
        (_command, env, _flags), = popen.started
        error_window.main(env, show=show)
    error_window.main({TITLE: "Example App", MESSAGE: "Example App stopped.", APP_ICON: ""}, show=show)

    assert shown == [("Example App", "Example App stopped.", ICON,
                      EXAMPLE_APPS_CHECKOUT.link("Example App", "Example App stopped.")),
                     ("Example App", "Example App stopped.", ICON, None),
                     ("Example App", "Example App stopped.", None, None)]
