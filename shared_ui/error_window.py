from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from app_support.copyable_alert import APP_ICON, MESSAGE, TITLE, WORK_ON_THIS_LINK, environment
from app_support.work_on_this import WorkOnThis


@dataclass(frozen=True)
class _LinkMadeByTheAskingProcess:
    made: str

    def link(self, _title: str, _message: str) -> str:
        return self.made


def show_error_in_a_process_of_its_own(title: str, message: str, *, icon: Path | None,
                                       work_on_this: WorkOnThis | None = None,
                                       popen: Callable[..., object] = subprocess.Popen) -> None:
    command = [str(Path(sys.executable).with_name("pythonw.exe")), "-m", "shared_ui.error_window"]
    env = environment(title, message, app_icon=icon, work_on_this=work_on_this,
                      inherited={**os.environ, "PYTHONPATH": os.pathsep.join(path for path in sys.path if path)})
    try:
        popen(command, env=env, creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_BREAKAWAY_FROM_JOB)
    except OSError:
        popen(command, env=env, creationflags=subprocess.CREATE_NO_WINDOW)


def _show_error(title: str, message: str, *, icon: Path | None, work_on_this: WorkOnThis | None) -> None:
    from shared_ui.alert import show_error  # noqa: PLC0415

    show_error(title, message, icon=icon, work_on_this=work_on_this)


def main(environ: Mapping[str, str] = os.environ, show: Callable[..., None] = _show_error) -> None:
    icon = environ.get(APP_ICON, "")
    link = environ.get(WORK_ON_THIS_LINK)
    work_on_this = _LinkMadeByTheAskingProcess(link) if link else None
    show(environ[TITLE], environ[MESSAGE], icon=Path(icon) if icon else None, work_on_this=work_on_this)


if __name__ == "__main__":
    main()
