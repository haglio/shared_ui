from __future__ import annotations

import json
import socket
from pathlib import Path

import pytest
from PIL import Image

from shared_ui.loading_relay import LoadingRelay, Look, panel_said
from shared_ui.palette import LOADING_ACCENT, PREVIEW_INK
from shared_ui.preview import Preview

STEPS = (("Starting the server...", 3.0), ("Reading the library...", 1.0), "Building the window...")


def _relay(**changes) -> tuple[LoadingRelay, list[str]]:
    sent: list[str] = []
    relay = LoadingRelay(**{"wordmark": "Scripture", "icon": None, "preview": None, "steps": STEPS,
                            "send": sent.append, **changes})
    return relay, sent


class TestWhatTheRelaySends:
    def test_each_step_said_arrives_as_the_panel_the_apps_own_loading_screen_would_show(self):
        relay, sent = _relay()

        relay.say("Reading the library...")

        panel = panel_said(sent[-1])
        assert (panel.wordmark, panel.status, panel.fraction) == (
            "Scripture", "Reading the library...", 0.6)

    def test_words_that_are_no_step_of_the_plan_leave_the_bar_where_it_was(self):
        relay, sent = _relay()
        relay.say("Reading the library...")

        relay.say("Tidying twelve records...")

        panel = panel_said(sent[-1])
        assert (panel.status, panel.fraction) == ("Tidying twelve records...", 0.6)

    def test_the_wordmark_wears_the_accent_and_a_previews_the_preview_ink(self):
        _plain, plain_sent = _relay()
        _preview, preview_sent = _relay(preview=Preview("the scene list"))

        _plain.say("Building the window...")
        _preview.say("Building the window...")

        assert panel_said(plain_sent[-1]).ink == LOADING_ACCENT
        assert panel_said(preview_sent[-1]).ink == PREVIEW_INK

    def test_the_apps_icon_comes_with_the_panel(self, tmp_path: Path):
        icon = tmp_path / "icon.png"
        Image.new("RGBA", (16, 16), (10, 200, 30, 255)).save(icon)
        relay, sent = _relay(icon=icon)

        relay.say("Building the window...")

        assert panel_said(sent[-1]).icon.getpixel((8, 8)) == (10, 200, 30, 255)

    def test_words_that_are_not_a_panel_are_no_panel(self):
        assert panel_said("not a panel") is None


@pytest.mark.parametrize("preview", [None, Preview(None), Preview("the scene list")])
@pytest.mark.parametrize("icon", [None, Path("icons/scripture.png")])
def test_a_look_written_down_reads_back_as_the_same_look(icon, preview):
    look = Look(wordmark="Scripture", icon=icon, preview=preview)

    assert Look.read(json.loads(json.dumps(look.written()))) == look


def test_a_relay_given_a_port_sends_each_panel_there():
    listener = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    listener.bind(("127.0.0.1", 0))
    relay = LoadingRelay.to_port(listener.getsockname()[1], wordmark="Scripture", icon=None,
                                 preview=None, steps=STEPS)

    relay.say("Building the window...")

    said, _ = listener.recvfrom(65536)
    listener.close()
    assert panel_said(said.decode("utf-8")).status == "Building the window..."
