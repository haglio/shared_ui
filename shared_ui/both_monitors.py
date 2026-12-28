from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

from shared_ui.geometry import GEOMETRIES, geometry_of_size


def by_geometry[Monitor](monitors: Iterable[Monitor], *,
                         size_of: Callable[[Monitor], tuple[int, int]]) -> dict[str, Monitor]:
    here: dict[str, Monitor] = {}
    for monitor in monitors:
        here.setdefault(geometry_of_size(*size_of(monitor)), monitor)
    return here


def missing_monitor(here: Mapping[str, object]) -> str | None:
    return next((geometry for geometry in GEOMETRIES if geometry not in here), None)


def refused_over_a_missing_monitor(app: str, here: Mapping[str, object], *,
                                   log: Callable[[str], None], warn: Callable[[str], None]) -> bool:
    missing = missing_monitor(here)
    if missing is None:
        return False
    log(f"The {missing} monitor is missing; not starting")
    warn(f"The {missing} monitor is missing. {app} needs both monitors to open.")
    return True
