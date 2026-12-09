from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path


def session_records(named: str = "local_*") -> Iterator[Path]:
    local = os.environ.get("LOCALAPPDATA")
    places = [Path(base) for base in (os.environ.get("APPDATA"), local) if base]
    if local:
        places += [cache / kind for cache in Path(local).glob("Packages/Claude_*/LocalCache")
                   for kind in ("Roaming", "Local")]
    places.append(Path.home() / "Library" / "Application Support")
    for place in places:
        for data_folder in (*place.glob("Claude*"), *place.glob("Claude*/*")):
            yield from data_folder.glob(f"claude-code-sessions/*/*/{named}.json")
