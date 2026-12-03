from __future__ import annotations

from shared_ui.app_row import Box, app_row


def test_the_logo_sits_in_the_corner_centered_on_the_buttons_height():
    assert app_row([]).logo == Box(8, 5, 24, 24)


def test_the_name_has_the_same_width_in_every_app_so_the_buttons_start_in_one_place():
    assert app_row([]).name == Box(36, 8, 108, 18)


def test_buttons_of_one_group_sit_a_button_gap_apart_and_groups_a_group_gap_apart():
    row = app_row([2, 1])

    assert row.buttons == ((Box(156, 8, 18, 18), Box(178, 8, 18, 18)),
                           (Box(208, 8, 18, 18),))


def test_the_row_is_as_tall_as_a_button_with_a_margin_above_and_below():
    assert app_row([1]).height == 34
