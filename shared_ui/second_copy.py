from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from shared_ui.alert import warn_offering

END_OTHER_AND_RETRY = "End other and retry"


class Copy(Protocol):
    def claim(self) -> int | None: ...

    def end_the_other(self) -> None: ...


def end_the_other_while_asked(copy: Copy, *, title: str, message: str, icon: Path | None,
                              ask: Callable[..., bool] | None = None) -> int | None:
    asking = ask or warn_offering
    while asking(title, message, action=END_OTHER_AND_RETRY, icon=icon):
        copy.end_the_other()
        claimed = copy.claim()
        if claimed is not None:
            return claimed
    return None
