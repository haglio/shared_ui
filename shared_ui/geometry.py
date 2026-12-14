from __future__ import annotations

PORTRAIT = "portrait"
LANDSCAPE = "landscape"
GEOMETRIES = (PORTRAIT, LANDSCAPE)


def geometry_of_size(width: int, height: int) -> str:
    return PORTRAIT if height > width else LANDSCAPE
