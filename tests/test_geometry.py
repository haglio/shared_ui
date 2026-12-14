from __future__ import annotations

from shared_ui.geometry import GEOMETRIES, LANDSCAPE, PORTRAIT, geometry_of_size


def test_an_item_taller_than_it_is_wide_is_portrait():
    assert geometry_of_size(1080, 1920) == PORTRAIT


def test_an_item_wider_than_it_is_tall_is_landscape():
    assert geometry_of_size(1920, 1080) == LANDSCAPE


def test_a_square_is_landscape_as_the_family_has_always_filed_one():
    assert geometry_of_size(1024, 1024) == LANDSCAPE


def test_the_words_are_the_ones_the_family_has_already_stored():
    assert (PORTRAIT, LANDSCAPE) == ("portrait", "landscape")


def test_the_geometries_are_portrait_then_landscape():
    assert GEOMETRIES == (PORTRAIT, LANDSCAPE)
