from __future__ import annotations

import pytest

from shared_ui.both_monitors import by_geometry, missing_monitor, refused_over_a_missing_monitor
from shared_ui.geometry import LANDSCAPE, PORTRAIT

WIDE, TALL = (1920, 1080), (1080, 1920)


def _here(*monitors: tuple[int, int]) -> dict[str, tuple[int, int]]:
    return by_geometry(monitors, size_of=lambda monitor: monitor)


def test_the_first_monitor_listed_of_each_geometry_is_the_one_used():
    assert _here(WIDE, TALL, (2560, 1440), (1440, 2560)) == {LANDSCAPE: WIDE, PORTRAIT: TALL}


@pytest.mark.parametrize(("here", "missing"), [
    ([WIDE, TALL], None),
    ([WIDE], PORTRAIT),
    ([WIDE, WIDE], PORTRAIT),
    ([TALL], LANDSCAPE),
])
def test_the_monitor_that_is_missing_is_named_by_its_geometry(here, missing):
    assert missing_monitor(_here(*here)) == missing


def test_with_both_monitors_here_an_app_opens_and_nothing_is_said():
    said = []

    refused = refused_over_a_missing_monitor("Example App", _here(WIDE, TALL), log=said.append, warn=said.append)

    assert (refused, said) == (False, [])


@pytest.mark.parametrize(("here", "missing"), [(WIDE, "portrait"), (TALL, "landscape")])
def test_with_one_missing_an_app_is_refused_and_the_window_says_which(here, missing):
    logged, said = [], []

    refused = refused_over_a_missing_monitor("Example App", _here(here), log=logged.append, warn=said.append)

    assert refused
    assert logged == [f"The {missing} monitor is missing; not starting"]
    assert said == [f"The {missing} monitor is missing. Example App needs both monitors to open."]
