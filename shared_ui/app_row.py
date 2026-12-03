from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple

from shared_ui.spacing import BUTTON_GAP, BUTTON_GROUP_GAP, BUTTON_SIZE_HUD, MARGIN_STANDARD

LOGO_SIZE = 24
NAME_WIDTH = 108


class Rect(NamedTuple):
    x: int
    y: int
    width: int
    height: int

    def holds(self, x: int, y: int) -> bool:
        return self.x <= x < self.x + self.width and self.y <= y < self.y + self.height


class AppRow(NamedTuple):
    height: int
    logo: Rect
    name: Rect
    buttons: tuple[tuple[Rect, ...], ...]


def app_row(group_sizes: Sequence[int]) -> AppRow:
    top = MARGIN_STANDARD
    logo = Rect(MARGIN_STANDARD, top + (BUTTON_SIZE_HUD - LOGO_SIZE) // 2, LOGO_SIZE, LOGO_SIZE)
    name = Rect(logo.x + LOGO_SIZE + BUTTON_GAP, top, NAME_WIDTH, BUTTON_SIZE_HUD)
    x = name.x + NAME_WIDTH + BUTTON_GROUP_GAP
    groups = []
    for size in group_sizes:
        group = []
        for _ in range(size):
            group.append(Rect(x, top, BUTTON_SIZE_HUD, BUTTON_SIZE_HUD))
            x += BUTTON_SIZE_HUD + BUTTON_GAP
        groups.append(tuple(group))
        x += BUTTON_GROUP_GAP - BUTTON_GAP
    return AppRow(top * 2 + BUTTON_SIZE_HUD, logo, name, tuple(groups))
