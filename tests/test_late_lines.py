from __future__ import annotations

from shared_ui.late_lines import LateMinute


def test_a_minute_writes_its_first_late_ones_by_themselves_and_sums_every_one_up():
    minute = LateMinute("Late presses", lines_a_minute=2)

    assert [minute.written_by_itself(lasted) for lasted in (0.2, 0.5, 0.3)] == [True, True, False]
    assert minute.summed_up() == ("Late presses over 60 s: 3, 1.00 s in all, worst 0.50 s, "
                                  "1 not written one by one")


def test_the_next_minute_starts_from_none():
    minute = LateMinute("Late presses", lines_a_minute=1)
    minute.written_by_itself(0.2)
    assert minute.any()
    minute.summed_up()

    assert not minute.any()
    assert minute.written_by_itself(0.2)


def test_it_announces_what_is_late_and_how_many_lines_a_minute_gets():
    assert LateMinute("Late presses", lines_a_minute=6).announced() == (
        "Late presses: each over 0.1 s is written, 6 a minute at most, and a minute that had one "
        "ends in a line summing them up")
