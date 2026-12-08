from __future__ import annotations

from pathlib import Path

from shared_ui.second_copy import END_OTHER_AND_RETRY, end_the_other_while_asked
from shared_ui.testing import asked_to_end_the_other_copy

ICON = Path("C:/made up/example/icon.ico")


class FakeCopy:
    def __init__(self, *claims: int | None) -> None:
        self.claims = list(claims)
        self.did: list[str] = []

    def claim(self) -> int | None:
        self.did.append("claim")
        return self.claims.pop(0)

    def end_the_other(self) -> None:
        self.did.append("end the other")


class FakeAsking:
    def __init__(self, *answers: bool) -> None:
        self.answers = list(answers)
        self.asked: list[tuple] = []

    def __call__(self, title: str, message: str, *, action: str, icon: Path | None) -> bool:
        self.asked.append((title, message, action, icon))
        return self.answers.pop(0)


def _ask(copy: FakeCopy, asking: FakeAsking) -> int | None:
    return end_the_other_while_asked(copy, title="Example App", message="Another copy is running.",
                                     icon=ICON, ask=asking)


def test_dismissing_the_question_ends_nothing_and_claims_nothing():
    copy = FakeCopy()
    asking = FakeAsking(False)

    assert _ask(copy, asking) is None
    assert copy.did == []
    assert asking.asked == [("Example App", "Another copy is running.", END_OTHER_AND_RETRY, ICON)]


def test_end_other_and_retry_ends_the_other_copy_and_claims_in_its_place():
    copy = FakeCopy(42)

    assert _ask(copy, FakeAsking(True)) == 42
    assert copy.did == ["end the other", "claim"]


def test_a_copy_still_holding_on_after_its_end_is_asked_about_again():
    copy = FakeCopy(None, 42)
    asking = FakeAsking(True, True)

    assert _ask(copy, asking) == 42
    assert copy.did == ["end the other", "claim", "end the other", "claim"]
    assert len(asking.asked) == 2


def test_the_button_says_end_other_and_retry():
    assert END_OTHER_AND_RETRY == "End other and retry"


def test_without_a_way_to_ask_it_asks_in_the_familys_warning_window():
    with asked_to_end_the_other_copy(return_value=False) as asked:
        assert end_the_other_while_asked(FakeCopy(), title="Example App", message="Another copy is running.",
                                         icon=ICON) is None

    asked.assert_called_once_with("Example App", "Another copy is running.", action=END_OTHER_AND_RETRY, icon=ICON)
