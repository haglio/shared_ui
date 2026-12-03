from __future__ import annotations

from shared_ui.app_row import Rect, app_row


def test_the_logo_sits_in_the_corner_centered_on_the_buttons_height():
    assert app_row([]).logo == Rect(8, 5, 24, 24)


def test_the_name_has_the_same_width_in_every_app_so_the_buttons_start_in_one_place():
    assert app_row([]).name == Rect(36, 8, 108, 18)


def test_buttons_of_one_group_sit_a_button_gap_apart_and_groups_a_group_gap_apart():
    row = app_row([2, 1])

    assert row.buttons == ((Rect(156, 8, 18, 18), Rect(178, 8, 18, 18)),
                           (Rect(208, 8, 18, 18),))


def test_the_row_is_as_tall_as_a_button_with_a_margin_above_and_below():
    assert app_row([1]).height == 34


def test_a_place_holds_the_points_inside_it_and_none_past_its_far_edges():
    place = Rect(10, 20, 5, 4)

    assert (place.holds(10, 20), place.holds(14, 23), place.holds(15, 20), place.holds(10, 24)) == (
        True, True, False, False)
