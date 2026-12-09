from __future__ import annotations

import json
import socket
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from pathlib import Path

from PIL import Image

from shared_ui.loading_panel import LoadingPanel, icon_image
from shared_ui.preview import Preview
from shared_ui.preview_icon_pil import in_preview_ink
from shared_ui.wordmark import wordmark_ink

Steps = Sequence[str | tuple[str, float]]


def work_done_before_each(steps: Steps) -> dict[str, float]:
    weighted = [(step, 1.0) if isinstance(step, str) else step for step in steps]
    total = sum(weight for _step, weight in weighted)
    done, before = 0.0, {}
    for step, weight in weighted:
        before[step] = done / total
        done += weight
    return before


def dressed_panel(*, wordmark: str, icon: Path | None, preview: Preview | None, status: str,
                  fraction: float | None, hint: str = "") -> LoadingPanel:
    return LoadingPanel(wordmark=wordmark, status=status, fraction=fraction, hint=hint,
                        ink=wordmark_ink(preview), icon=inked(icon_image(icon), preview))


def inked(icon: Image.Image | None, preview: Preview | None) -> Image.Image | None:
    return icon if icon is None or preview is None else in_preview_ink(icon)


def after_the_step(panel: LoadingPanel, step: str, done_before: dict[str, float],
                   carried: Callable[[float], float] = lambda fraction: fraction) -> LoadingPanel:
    known = done_before.get(step)
    return replace(panel, status=step,
                   fraction=panel.fraction if known is None else carried(known))


@dataclass(frozen=True)
class Look:
    wordmark: str
    icon: Path | None
    preview: Preview | None

    def written(self) -> dict:
        return {"wordmark": self.wordmark, "icon": None if self.icon is None else str(self.icon),
                "preview": None if self.preview is None else self.preview.feature,
                "is_preview": self.preview is not None}

    @classmethod
    def read(cls, written: dict) -> Look:
        return cls(wordmark=written["wordmark"],
                   icon=None if written["icon"] is None else Path(written["icon"]),
                   preview=Preview(written["preview"]) if written["is_preview"] else None)


class LoadingRelay:
    def __init__(self, *, wordmark: str, icon: Path | None, preview: Preview | None, steps: Steps,
                 send: Callable[[str], None]) -> None:
        self._said = Look(wordmark, icon, preview).written()
        self._done_before = work_done_before_each(steps)
        self._panel = LoadingPanel(wordmark=wordmark, status="", fraction=0.0)
        self._send = send

    @classmethod
    def to_port(cls, port: int, **relay) -> LoadingRelay:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        return cls(**relay, send=lambda text: sock.sendto(text.encode("utf-8"), ("127.0.0.1", port)))

    def say(self, step: str) -> None:
        self._panel = after_the_step(self._panel, step, self._done_before)
        with suppress(OSError):
            self._send(json.dumps({**self._said, "status": self._panel.status,
                                   "fraction": self._panel.fraction}))


def panel_said(text: str) -> LoadingPanel | None:
    try:
        said = json.loads(text)
        look = Look.read(said)
        return dressed_panel(wordmark=look.wordmark, icon=look.icon, preview=look.preview,
                             status=said["status"], fraction=said["fraction"])
    except (ValueError, KeyError, TypeError):
        return None
