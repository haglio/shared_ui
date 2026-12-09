from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

from app_support.copyable_alert import APP_ICON, MESSAGE, TITLE
from app_support.work_on_this import WorkOnThis

WORK_ON_THIS_APP = "HAGLIO_ALERT_WORK_ON_THIS_APP"
WORK_ON_THIS_CHECKOUT = "HAGLIO_ALERT_WORK_ON_THIS_CHECKOUT"
WORK_ON_THIS_WHERE = "HAGLIO_ALERT_WORK_ON_THIS_WHERE"


def show_error_in_a_process_of_its_own(title: str, message: str, *, icon: Path | None,
                                       work_on_this: WorkOnThis | None = None,
                                       popen: Callable[..., object] = subprocess.Popen) -> None:
    command = [str(Path(sys.executable).with_name("pythonw.exe")), "-m", "shared_ui.error_window"]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(path for path in sys.path if path),
           TITLE: title, MESSAGE: message, APP_ICON: str(icon or "")}
    if work_on_this is not None:
        env |= {WORK_ON_THIS_APP: work_on_this.app, WORK_ON_THIS_CHECKOUT: str(work_on_this.checkout),
                WORK_ON_THIS_WHERE: work_on_this.where_to_look}
    try:
        popen(command, env=env, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_BREAKAWAY_FROM_JOB)
    except OSError:
        popen(command, env=env, creationflags=subprocess.CREATE_NO_WINDOW)


def _show_error(title: str, message: str, *, icon: Path | None, work_on_this: WorkOnThis | None) -> None:
    from shared_ui.alert import show_error  # noqa: PLC0415

    show_error(title, message, icon=icon, work_on_this=work_on_this)


def main(environ: Mapping[str, str] = os.environ, show: Callable[..., None] = _show_error) -> None:
    icon = environ.get(APP_ICON, "")
    app = environ.get(WORK_ON_THIS_APP)
    work_on_this = (WorkOnThis(app, Path(environ[WORK_ON_THIS_CHECKOUT]), environ.get(WORK_ON_THIS_WHERE, ""))
                    if app else None)
    show(environ[TITLE], environ[MESSAGE], icon=Path(icon) if icon else None, work_on_this=work_on_this)


if __name__ == "__main__":
    main()
