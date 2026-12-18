"""The desktop paints these with QPainter and the HUDs with Pillow, since an mpv overlay
takes a bitmap and a Funestra process holds no Qt."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

from shared_ui.geometry import LANDSCAPE, PORTRAIT

CANVAS = 48.0

PEN_WIDTH = 5.0


@dataclass(frozen=True)
class Line:
    x1: float
    y1: float
    x2: float
    y2: float
    width: float = PEN_WIDTH


@dataclass(frozen=True)
class Polyline:
    points: tuple[tuple[float, float], ...]
    width: float = PEN_WIDTH


@dataclass(frozen=True)
class Polygon:
    points: tuple[tuple[float, float], ...]
    fill: bool = True
    width: float = PEN_WIDTH
    round_radius: float = 0.0


@dataclass(frozen=True)
class RoundedRect:
    x: float
    y: float
    w: float
    h: float
    radius: float
    fill: bool = False
    width: float = PEN_WIDTH


@dataclass(frozen=True)
class Ellipse:
    cx: float
    cy: float
    rx: float
    ry: float
    fill: bool = False
    width: float = PEN_WIDTH


@dataclass(frozen=True)
class Arc:
    """``start`` and ``span`` are degrees counter-clockwise from 3 o'clock, as QPainter takes them."""

    x: float
    y: float
    w: float
    h: float
    start: float
    span: float
    width: float = PEN_WIDTH


@dataclass(frozen=True)
class Path:
    commands: tuple[tuple, ...]
    frame: float = CANVAS


def _chevron(pointing_left: bool) -> tuple:
    near, far, upper, lower = 15, 31, 9, 39
    if pointing_left:
        return (Polyline(((far, upper), (near, 24), (far, lower))),)
    return (Polyline(((near, upper), (far, 24), (near, lower))),)


def _arrow(pointing_left: bool) -> tuple:
    tail, tip, upper, lower, back = 40, 8, 13, 35, 11
    if not pointing_left:
        tail, tip, back = tip, tail, -back
    return (Line(tail, 24, tip, 24, 4.5),
            Polyline(((tip + back, upper), (tip, 24), (tip + back, lower)), 4.5))


def _turned_a_quarter(shapes: tuple) -> tuple:
    def turned(shape):
        if isinstance(shape, Line):
            return Line(shape.y1, shape.x1, shape.y2, shape.x2, shape.width)
        return Polyline(tuple((y, x) for x, y in shape.points), shape.width)

    return tuple(turned(shape) for shape in shapes)


_RETICLE_RING = 12.0
_RETICLE_TICK_FROM = 4.0
_RETICLE_TICK_TO = 17.0
_RETICLE_PEN = 4.0


def _reticle() -> tuple:
    middle = CANVAS / 2
    near, far = _RETICLE_TICK_FROM, _RETICLE_TICK_TO
    across = Line(near, middle, far, middle, _RETICLE_PEN)
    mirrored = Line(CANVAS - far, middle, CANVAS - near, middle, _RETICLE_PEN)
    return (Ellipse(middle, middle, _RETICLE_RING, _RETICLE_RING, width=_RETICLE_PEN),
            across, mirrored, *_turned_a_quarter((across, mirrored)))


_FILM_TOP, _FILM_BOTTOM = 13.0, 35.0
_FILM_FRAME_LEFT, _FILM_FRAME_RIGHT = 11.0, 37.0
_FILM_EDGE_REACH = 6.0
_FILM_PEN = 3.6
_FILM_ARROW_TAIL, _FILM_ARROW_TIP, _FILM_ARROW_HEAD = 17.0, 31.0, 5.0


def _film() -> tuple:
    middle = (_FILM_TOP + _FILM_BOTTOM) / 2
    edge_from, edge_to = _FILM_FRAME_LEFT - _FILM_EDGE_REACH, _FILM_FRAME_RIGHT + _FILM_EDGE_REACH
    head_back = _FILM_ARROW_TIP - _FILM_ARROW_HEAD
    return (
        Line(edge_from, _FILM_TOP, edge_to, _FILM_TOP, _FILM_PEN),
        Line(edge_from, _FILM_BOTTOM, edge_to, _FILM_BOTTOM, _FILM_PEN),
        Line(_FILM_FRAME_LEFT, _FILM_TOP, _FILM_FRAME_LEFT, _FILM_BOTTOM, _FILM_PEN),
        Line(_FILM_FRAME_RIGHT, _FILM_TOP, _FILM_FRAME_RIGHT, _FILM_BOTTOM, _FILM_PEN),
        Line(_FILM_ARROW_TAIL, middle, _FILM_ARROW_TIP, middle, _FILM_PEN),
        Polyline(((head_back, middle - _FILM_ARROW_HEAD), (_FILM_ARROW_TIP, middle),
                  (head_back, middle + _FILM_ARROW_HEAD)), _FILM_PEN),
    )


_HISTORY_RING = (11, 13, 26, 26)


def _history_arrow(forward: bool) -> tuple:
    if forward:
        return (
            Arc(*_HISTORY_RING, 80, 285),
            Polygon(((39, 14), (24, 5), (24, 23))),
        )
    return (
        Arc(*_HISTORY_RING, 175, 285),
        Polygon(((9, 14), (24, 5), (24, 23))),
    )


def _star_points(cx: float, cy: float, *, outer: float, inner: float) -> tuple:
    points = []
    for index in range(10):
        angle = -math.pi / 2 + index * math.pi / 5
        radius = outer if index % 2 == 0 else inner
        points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return tuple(points)


def _star(filled: bool) -> tuple:
    return (Polygon(_star_points(24, 25, outer=17, inner=7), fill=filled, width=3),)


def _shield() -> tuple:
    left, right, top, shoulder, bow, foot = 10.0, 38.0, 6.0, 20.0, 33.0, 43.0

    def down_to_the_point(side: float) -> list[tuple[float, float]]:
        return [(side + (24 - side) * t * t,
                 (1 - t) ** 2 * shoulder + 2 * (1 - t) * t * bow + t * t * foot)
                for t in (step / 8 for step in range(9))]

    up_from_the_point = down_to_the_point(left)[::-1][1:]
    return (Polygon(((left, top), (right, top), *down_to_the_point(right),
                     *up_from_the_point), fill=False),)


_PLUS_BAR = 7.0
_PLUS_REACH = 15.0


def _plus_outline() -> tuple:
    half, arm = _PLUS_BAR / 2, _PLUS_REACH + _PLUS_BAR / 2
    points = []
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        px, py = -dy, dx
        for along, across in ((arm, -half), (arm, half), (half, half)):
            points.append((24 + dx * along + px * across,
                           24 + dy * along + py * across))
    return (Polygon(tuple(points), fill=False, width=2.4),)


_FILTERED_SIGN_CENTER = 16.0
_FILTERED_SIGN_REACH = 10.0


def _a_funnel_opening_at(mouth: float) -> Polygon:
    return Polygon(
        ((17, mouth), (45, mouth), (33.5, mouth + 10), (33.5, 45), (28.5, 41), (28.5, mouth + 10)),
        fill=False, width=3.2)


def _enhance_filter() -> tuple:
    x = y = _FILTERED_SIGN_CENTER
    bar, reach = 6.0, _FILTERED_SIGN_REACH
    the_plus = (
        Line(x, y - reach, x, y + reach, bar),
        Line(x - reach, y, x + reach, y, bar),
    )
    return (*the_plus, _a_funnel_opening_at(y + reach))


def _favorite_filter() -> tuple:
    center = _FILTERED_SIGN_CENTER
    the_star = Polygon(_star_points(center, center, outer=13, inner=5.5), fill=True, width=3)
    return (the_star, _a_funnel_opening_at(center + _FILTERED_SIGN_REACH))


def _copy() -> tuple:
    radius = 3.5
    return (
        Line(16, 13.5, 16, 9.5),
        Arc(16, 6, 7, 7, 90, 90),
        Line(19.5, 6, 36.5, 6),
        Arc(33, 6, 7, 7, 0, 90),
        Line(40, 9.5, 40, 28.5),
        Arc(33, 25, 7, 7, 270, 90),
        Line(36.5, 32, 34.5, 32),
        RoundedRect(8, 16, 24, 26, radius),
    )


def _loop() -> tuple:
    an_arrow_round_the_top = (
        Line(12, 13, 32, 13),
        Arc(25, 13, 14, 14, 0, 90),
        Polygon(((34.5, 20), (43.5, 20), (39, 29))),
    )
    an_arrow_chasing_it_round_the_bottom = (
        Line(36, 35, 16, 35),
        Arc(9, 21, 14, 14, 180, 90),
        Polygon(((13.5, 28), (4.5, 28), (9, 19))),
    )
    return (*an_arrow_round_the_top, *an_arrow_chasing_it_round_the_bottom)


def _reset() -> tuple:
    cx, cy, root, tip = 20.0, 20.0, 10.0, 15.0
    teeth = tuple(
        Line(cx + root * math.cos(a), cy + root * math.sin(a),
             cx + tip * math.cos(a), cy + tip * math.sin(a), 4.5)
        for a in (index * math.pi / 4 for index in range(8))
    )
    a_gear = (Ellipse(cx, cy, root, root, width=4.5), *teeth, Ellipse(cx, cy, 3.5, 3.5, width=3))
    a_circular_arrow_at_its_corner = (
        Arc(28, 28, 16, 16, 35, 250, 3.6),
        Polygon(((45.5, 33), (39, 30.5), (41, 38))),
    )
    return (*a_gear, *a_circular_arrow_at_its_corner)


def _power() -> tuple:
    ring_broken_at_the_top = Arc(9.0, 12.0, 30.0, 30.0, 128, 284)
    bar_standing_in_the_break = Line(24, 6, 24, 24)
    return (ring_broken_at_the_top, bar_standing_in_the_break)


def _toward_the_middle(value: float, scale: float) -> float:
    return CANVAS / 2 + (value - CANVAS / 2) * scale


def _shrunk_toward_the_middle(shapes: tuple, scale: float) -> tuple:
    def shrunk(shape):
        if isinstance(shape, Arc):
            return Arc(_toward_the_middle(shape.x, scale), _toward_the_middle(shape.y, scale),
                       shape.w * scale, shape.h * scale, shape.start, shape.span, shape.width * scale)
        return Line(_toward_the_middle(shape.x1, scale), _toward_the_middle(shape.y1, scale),
                    _toward_the_middle(shape.x2, scale), _toward_the_middle(shape.y2, scale),
                    shape.width * scale)

    return tuple(shrunk(shape) for shape in shapes)


def _restart() -> tuple:
    quit_at_three_quarters_size = _shrunk_toward_the_middle(_power(), 0.75)
    arrow_round_it_counterclockwise = Arc(3, 3, 42, 42, 110.8, 299.2, 3.5)
    its_head_pointing_into_the_gap_over_the_bar = Polygon(((29.8, 1.5), (42.0, 2.6), (34.3, 11.7)))
    return (*quit_at_three_quarters_size, arrow_round_it_counterclockwise,
            its_head_pointing_into_the_gap_over_the_bar)


def _question(scale: float = 1.0, pen: float = PEN_WIDTH) -> tuple:
    def toward_the_middle(value: float) -> float:
        return _toward_the_middle(value, scale)

    return (
        Arc(toward_the_middle(14), toward_the_middle(6), 20 * scale, 20 * scale, -25, 215, pen),
        Line(toward_the_middle(33.1), toward_the_middle(20.2), 24, toward_the_middle(31), pen),
        Ellipse(24, toward_the_middle(40), 0.6 * pen, 0.6 * pen, fill=True),
    )


STAND_IN = (RoundedRect(4, 4, 40, 40, 9, width=3.6), *_question(scale=0.68, pen=4.0))


_PAIR_LANES = (13.0, 35.0)
_PAIR_TAIL = 5.0
_PAIR_NECK = 32.0
_PAIR_TIP = 43.0
_PAIR_HALF_HEAD = 6.5
_PAIR_PEN = 4.5


def _shuffle() -> tuple:
    shapes: list = []
    for start, end in zip(_PAIR_LANES, reversed(_PAIR_LANES), strict=True):
        shapes.append(Line(_PAIR_TAIL, start, _PAIR_NECK, end, _PAIR_PEN))
        shapes.append(Polygon(((_PAIR_TIP, end),
                               (_PAIR_NECK, end - _PAIR_HALF_HEAD),
                               (_PAIR_NECK, end + _PAIR_HALF_HEAD))))
    return tuple(shapes)


def _calendar() -> tuple:
    return (
        RoundedRect(6, 10, 36, 32, 4, width=3.6),
        Line(6, 19.5, 42, 19.5, 3.6),
        Line(16, 5, 16, 13, 3.6),
        Line(32, 5, 32, 13, 3.6),
        RoundedRect(26, 26, 9, 9, 1.5, fill=True),
    )


_STACK_LEFT, _STACK_RIGHT = 9.0, 39.0
_LID_MIDDLE = 11.0
_RIM_CURVE = 5.0
_CYLINDER_HEIGHT = 9.0
_CYLINDERS = 3
_STACK_PEN = 3.6


def _database() -> tuple:
    radius = (_STACK_RIGHT - _STACK_LEFT) / 2
    rim_middles = [_LID_MIDDLE + n * _CYLINDER_HEIGHT for n in range(1, _CYLINDERS + 1)]
    return (
        Ellipse(_STACK_LEFT + radius, _LID_MIDDLE, radius, _RIM_CURVE, width=_STACK_PEN),
        *(Arc(_STACK_LEFT, middle - _RIM_CURVE, 2 * radius, 2 * _RIM_CURVE, 180, 180, _STACK_PEN)
          for middle in rim_middles),
        Line(_STACK_LEFT, _LID_MIDDLE, _STACK_LEFT, rim_middles[-1], _STACK_PEN),
        Line(_STACK_RIGHT, _LID_MIDDLE, _STACK_RIGHT, rim_middles[-1], _STACK_PEN),
    )


def _upright_arrow(column: float, *, pointing_up: bool) -> tuple:
    def along(distance: float) -> float:
        return CANVAS - distance if pointing_up else distance

    neck = along(_PAIR_NECK)
    return (
        Line(column, along(_PAIR_TAIL), column, neck, _PAIR_PEN),
        Polygon(((column, along(_PAIR_TIP)),
                 (column - _PAIR_HALF_HEAD, neck),
                 (column + _PAIR_HALF_HEAD, neck))),
    )


_WAVE_LEFT, _WAVE_RIGHT, _WAVE_CREST, _WAVE_TROUGH = 6, 42, 11, 37
_WAVE_HALFWAY, _WAVE_LEVEL = (_WAVE_LEFT + _WAVE_RIGHT) / 2, (_WAVE_CREST + _WAVE_TROUGH) / 2
_POINTS_ALONG_A_WAVE = 36


_HOW_LONG_A_WAVE_LINGERS_AT_ITS_ENDS = 0.6


def _lingering_at_its_ends(swing: float) -> float:
    return math.copysign(abs(swing) ** _HOW_LONG_A_WAVE_LINGERS_AT_ITS_ENDS, swing)


def _one_wave_from_trough_to_trough() -> tuple:
    reach = _WAVE_TROUGH - _WAVE_LEVEL
    along = [step / _POINTS_ALONG_A_WAVE for step in range(_POINTS_ALONG_A_WAVE + 1)]
    return (Polyline(tuple(
        (_WAVE_LEFT + part * (_WAVE_RIGHT - _WAVE_LEFT),
         _WAVE_LEVEL + reach * _lingering_at_its_ends(math.cos(math.tau * part)))
        for part in along)),)


def _wave_through(*points: tuple[float, float]) -> tuple:
    return (Polyline(points),)


_LEFT_CREST, _LEFT_TROUGH, _LEFT_LEVEL = (
    (_WAVE_LEFT, _WAVE_CREST), (_WAVE_LEFT, _WAVE_TROUGH), (_WAVE_LEFT, _WAVE_LEVEL))
_HALFWAY_CREST, _HALFWAY_TROUGH = (_WAVE_HALFWAY, _WAVE_CREST), (_WAVE_HALFWAY, _WAVE_TROUGH)
_RIGHT_CREST, _RIGHT_TROUGH, _RIGHT_LEVEL = (
    (_WAVE_RIGHT, _WAVE_CREST), (_WAVE_RIGHT, _WAVE_TROUGH), (_WAVE_RIGHT, _WAVE_LEVEL))
_HALF_A_WAVE_WIDE, _A_WAVE_TALL = _WAVE_HALFWAY - _WAVE_LEFT, _WAVE_TROUGH - _WAVE_CREST


def _flip_ends() -> tuple:
    up_lane, down_lane = _PAIR_LANES
    return (*_upright_arrow(up_lane, pointing_up=True),
            *_upright_arrow(down_lane, pointing_up=False))


_TIMELINE = Line(5, 37.5, 43, 37.5, 3.4)
_CLIP_TOP = 12.0
_CLIP_HEIGHT = 18.0
_CLIPS_END = 17.0


def _clip_on_the_timeline(end: float) -> tuple:
    return (_TIMELINE,
            RoundedRect(_TIMELINE.x1, _CLIP_TOP, end - _TIMELINE.x1, _CLIP_HEIGHT, 3.5, fill=True))


_JUMP_SHORT_CLIP = RoundedRect(8, 5, 8, 10, 2.5, fill=True)
_JUMP_LONG_CLIP = RoundedRect(20, 5, 20, 10, 2.5, fill=True)
_JUMP_ARROW_Y = 31.0
_JUMP_STEM = 8.0
_JUMP_HALF_HEAD = 11.0


def _clip_scene_jump(to_scene: bool) -> tuple:
    tail, neck, tip = 16.0, 25.0, 35.0
    if not to_scene:
        tail, neck, tip = (CANVAS - x for x in (tail, neck, tip))
    return (
        _JUMP_SHORT_CLIP,
        _JUMP_LONG_CLIP,
        Line(tail, _JUMP_ARROW_Y, neck, _JUMP_ARROW_Y, _JUMP_STEM),
        Polygon(((tip, _JUMP_ARROW_Y),
                 (neck, _JUMP_ARROW_Y - _JUMP_HALF_HEAD),
                 (neck, _JUMP_ARROW_Y + _JUMP_HALF_HEAD))),
    )


def _compilation() -> tuple:
    return tuple(
        RoundedRect(16 - 4 * step, 5 + 5.5 * step, 24, 26, 3, width=3.2)
        for step in range(3)
    )


def _headset() -> tuple:
    a_visor = RoundedRect(6, 14, 36, 20, 8, width=3.6)
    two_lenses = (Ellipse(16, 24, 5, 5, fill=True), Ellipse(32, 24, 5, 5, fill=True))
    a_strap_either_side = (Line(1, 21, 6, 21, 3.4), Line(42, 21, 47, 21, 3.4))
    return (a_visor, *two_lenses, *a_strap_either_side)


def _monitor() -> tuple:
    a_screen = RoundedRect(5, 9, 38, 26, 3, width=3.6)
    a_stem_under_it = Line(24, 35, 24, 40, 3.6)
    a_foot = Line(14, 41, 34, 41, 3.6)
    return (a_screen, a_stem_under_it, a_foot)


def _screen_arrow_down() -> tuple:
    a_screen = RoundedRect(6, 4, 36, 22, 3, width=3.6)
    an_arrow_out_through_its_foot = (Line(24, 12, 24, 43, 4.5),
                                     Polyline(((15, 34), (24, 43), (33, 34)), 4.5))
    return (a_screen, *an_arrow_out_through_its_foot)


def _vr_hemisphere() -> tuple:
    return (
        Arc(4, 6, 40, 52, 0, 180, 3.6),
        Arc(4, 22, 40, 20, 180, 180, 3.6),
        Arc(14, 6, 20, 52, 0, 180, 2.8),
        Arc(9, 14, 30, 16, 180, 180, 2.8),
    )


def _flat_2d() -> tuple:
    lean, top, lower = 10.0, 10.0, 38.0

    def edge(y: float) -> tuple[float, float]:
        shift = lean * (y - top) / (lower - top)
        return 14.0 - shift, 44.0 - shift

    left_top, right_top = edge(top)
    left_low, right_low = edge(lower)
    lines = []
    for fraction in (1 / 3, 2 / 3):
        y = top + (lower - top) * fraction
        left, right = edge(y)
        lines.append(Line(left, y, right, y, 2.6))
        lines.append(Line(left_top + (right_top - left_top) * fraction, top,
                          left_low + (right_low - left_low) * fraction, lower, 2.6))
    return (
        Polygon(((left_top, top), (right_top, top), (right_low, lower), (left_low, lower)),
                fill=False, width=3.4),
        *lines,
    )


def _versions() -> tuple:
    two_sheets_leaning_apart = (
        RoundedRect(22, 5, 21, 26, 3, width=3.4),
        RoundedRect(5, 17, 21, 26, 3, width=3.4),
    )
    a_swap_arrow_across_them = (
        Line(15, 33, 33, 15, 4.0),
        Polygon(((36, 12), (26, 13), (35, 22))),
        Polygon(((12, 36), (22, 35), (13, 26))),
    )
    return (*two_sheets_leaning_apart, *a_swap_arrow_across_them)


def _funscript_jump() -> tuple:
    an_arrow = (Line(4, 24, 15, 24, 4.5), Polygon(((25, 24), (14, 17), (14, 31))))
    the_f_it_runs_into = (
        Line(31, 8, 31, 40, 4.5),
        Line(31, 8, 44, 8, 4.5),
        Line(31, 22, 41, 22, 4.5),
    )
    return (*an_arrow, *the_f_it_runs_into)


_COLUMN = RoundedRect(28, 8, 15, 32, 3, width=3.4)
_SLEEVE_X, _SLEEVE_W, _SLEEVE_H = 6.0, 15.0, 13.0
_SLEEVE_MIDDLE_X = _SLEEVE_X + _SLEEVE_W / 2
_ARROW_HALF = 7.0
_ARROW_PEN = 4.0
_SLEEVE_RAISED = 8.0
_SLEEVE_SETTLED = 27.0
_SLEEVE_BETWEEN = (_SLEEVE_RAISED + _SLEEVE_SETTLED) / 2
_SHORT_OF_THE_SLEEVE = 4.0
_HEAD_TO_BASE = 10.0
_IN_FROM_THE_FRAME_S_EDGE = 3.0
_HEAD_TO_BASE_AWAY = 9.0


def _sleeve(top: float) -> tuple:
    middle = top + _SLEEVE_H / 2
    return (
        RoundedRect(_SLEEVE_X, top, _SLEEVE_W, _SLEEVE_H, 4, width=3.4),
        Line(_SLEEVE_X + _SLEEVE_W, middle, 28, middle, 3.0),
    )


def _the_device(sleeve_top: float) -> tuple:
    return (_COLUMN, *_sleeve(sleeve_top))


def _hold_arrow(tip: float, base: float) -> tuple:
    tail = base + (base - tip) * 0.7
    return (
        Line(_SLEEVE_MIDDLE_X, tail, _SLEEVE_MIDDLE_X, base, _ARROW_PEN),
        Polygon(((_SLEEVE_MIDDLE_X, tip), (_SLEEVE_MIDDLE_X - _ARROW_HALF, base),
                 (_SLEEVE_MIDDLE_X + _ARROW_HALF, base))),
    )


def _an_arrow_down_at_the_sleeve(top: float) -> tuple:
    tip = top - _SHORT_OF_THE_SLEEVE
    return _hold_arrow(tip, tip - _HEAD_TO_BASE)


def _an_arrow_up_at_the_sleeve(top: float) -> tuple:
    tip = top + _SLEEVE_H + _SHORT_OF_THE_SLEEVE
    return _hold_arrow(tip, tip + _HEAD_TO_BASE)


def _arrows_away_from_the_sleeve() -> tuple:
    upper_tip, lower_tip = _IN_FROM_THE_FRAME_S_EDGE, CANVAS - _IN_FROM_THE_FRAME_S_EDGE
    return (*_hold_arrow(upper_tip, upper_tip + _HEAD_TO_BASE_AWAY),
            *_hold_arrow(lower_tip, lower_tip - _HEAD_TO_BASE_AWAY))


def _park() -> tuple:
    return (*_the_device(_SLEEVE_SETTLED), *_an_arrow_down_at_the_sleeve(_SLEEVE_SETTLED))


def _retract() -> tuple:
    return (*_the_device(_SLEEVE_RAISED), *_an_arrow_up_at_the_sleeve(_SLEEVE_RAISED))


def _release() -> tuple:
    return (*_the_device(_SLEEVE_BETWEEN), *_arrows_away_from_the_sleeve())


_CROSS_HALF = 6.0
_CROSS_PEN = _ARROW_PEN * 0.9


def _a_cross_where_an_arrowhead_was(middle: float) -> tuple:
    left, right = _SLEEVE_MIDDLE_X - _CROSS_HALF, _SLEEVE_MIDDLE_X + _CROSS_HALF
    upper, lower = middle - _CROSS_HALF, middle + _CROSS_HALF
    return (
        Line(left, upper, right, lower, _CROSS_PEN),
        Line(left, lower, right, upper, _CROSS_PEN),
    )


def _control_off() -> tuple:
    return (*_the_device(_SLEEVE_BETWEEN),
            *_a_cross_where_an_arrowhead_was(8), *_a_cross_where_an_arrowhead_was(40))


_AS_CHUNKY_AS_THE_TRANSPORT = PEN_WIDTH + 1


def _expand_horizontal() -> tuple:
    return (
        Line(15, 24, 33, 24, _AS_CHUNKY_AS_THE_TRANSPORT),
        Polygon(((5, 24), (17, 13), (17, 35))),
        Polygon(((43, 24), (31, 13), (31, 35))),
    )


_FRAME_SHORT = 28.0
_FRAME_LONG = 42.0
_FRAME_RADIUS = 5.0
_FRAMES_GAP = 4.0


def _frame(left: float, width: float, height: float) -> RoundedRect:
    return RoundedRect(left, (CANVAS - height) / 2, width, height, _FRAME_RADIUS)


def _centered_frame(width: float, height: float) -> RoundedRect:
    return _frame((CANVAS - width) / 2, width, height)


_UPRIGHT_FRAME = _centered_frame(_FRAME_SHORT, _FRAME_LONG)
_LYING_DOWN_FRAME = _centered_frame(_FRAME_LONG, _FRAME_SHORT)


def _upright_cut_from_lying_down() -> tuple:
    width = _FRAME_SHORT * _FRAME_SHORT / _FRAME_LONG
    return (_LYING_DOWN_FRAME, _centered_frame(width, _FRAME_SHORT))


def _upright_beside_lying_down() -> tuple:
    short_and_long_together = CANVAS - 2 * PEN_WIDTH - _FRAMES_GAP
    short = short_and_long_together / (1 + _FRAME_LONG / _FRAME_SHORT)
    long = short * _FRAME_LONG / _FRAME_SHORT
    left = (CANVAS - (short + _FRAMES_GAP + long)) / 2
    return (_frame(left, short, long), _frame(left + short + _FRAMES_GAP, long, short))


_A_RIM_ROUND_THE_STAR = 3.0


def _star_ring() -> tuple:
    (star,) = _star(filled=True)
    return (Polygon(star.points, fill=True, round_radius=_A_RIM_ROUND_THE_STAR),)


_THUMBS_UP = Path((
    ("R", 1.5, 10, 4, 12, 0.8),
    ("M", 7, 11), ("L", 11.2, 3.2), ("Q", 12.2, 1.6, 13.6, 2.4), ("Q", 15, 3.4, 14.5, 5.5),
    ("L", 13.4, 9.5), ("L", 20, 9.5), ("Q", 22.4, 9.6, 22.2, 12), ("L", 20.6, 19.8),
    ("Q", 20.1, 22, 17.8, 22), ("L", 9, 22), ("Q", 7, 22, 7, 20), ("Z",),
), frame=24.0)

_REGENERATE_CORNER = (
    Arc(29, 29, 15, 15, 35, 250, 3.4),
    Polygon(((45, 33), (39, 31), (41, 38))),
)


def _double_chevron(pointing_left: bool) -> tuple:
    first, second, tip = (7.0, 25.0, 14.0) if not pointing_left else (41.0, 23.0, -14.0)
    return tuple(Polyline(((x, 10), (x + tip, 24), (x, 38))) for x in (first, second))


def _lock(*, open_: bool) -> tuple:
    body = RoundedRect(10, 21, 28, 21, 4, width=4)
    keyhole = Ellipse(24, 31, 2.8, 2.8, fill=True)
    if open_:
        shackle = (Line(32, 21, 32, 13, 4), Arc(16, 5, 16, 16, 0, 180, 4), Line(16, 13, 16, 15, 4))
    else:
        shackle = (Line(32, 21, 32, 15, 4), Arc(16, 7, 16, 16, 0, 180, 4), Line(16, 15, 16, 21, 4))
    return (body, *shackle, keyhole)


_TORN_EDGE = ((23, 11), (19, 17), (24, 23), (20, 29), (22, 35))
_TORN_APART = (3, 2)
_TORN_PEN = 3.4


def _torn_photo() -> tuple:
    across = tuple((x + _TORN_APART[0], y + _TORN_APART[1]) for x, y in _TORN_EDGE)
    left = Polyline(((5, 11), (5, 35), *reversed(_TORN_EDGE), (5, 11)), _TORN_PEN)
    right = Polyline((*across, (43, 37), (43, 13), across[0]), _TORN_PEN)
    return (left, right, Ellipse(12, 18, 2.8, 2.8, fill=True), Polygon(((28, 34), (35, 25), (41, 34))))


def _crescent() -> tuple:
    (ox, oy, outer), (ix, iy, inner) = (22.0, 25.0, 17.0), (31.0, 17.0, 13.0)
    distance = math.dist((ox, oy), (ix, iy))
    along = (outer ** 2 - inner ** 2 + distance ** 2) / (2 * distance)
    across = math.sqrt(outer ** 2 - along ** 2)
    ux, uy = (ix - ox) / distance, (iy - oy) / distance
    tips = [(ox + along * ux - across * uy * side, oy + along * uy + across * ux * side)
            for side in (1, -1)]

    def angle(cx, cy, point):
        return math.atan2(point[1] - cy, point[0] - cx)

    def run(center, radius, start, end, steps):
        return [(center[0] + radius * math.cos(start + (end - start) * k / steps),
                 center[1] + radius * math.sin(start + (end - start) * k / steps))
                for k in range(steps + 1)]

    o0, o1 = angle(ox, oy, tips[0]), angle(ox, oy, tips[1])
    if o1 < o0:
        o1 += 2 * math.pi
    i0, i1 = angle(ix, iy, tips[1]), angle(ix, iy, tips[0])
    if i1 > i0:
        i1 -= 2 * math.pi
    rim = run((ox, oy), outer, o0, o1, 24) + run((ix, iy), inner, i0, i1, 16)[1:-1]
    return (Polygon(tuple(rim), fill=False, width=4),)


def _cog() -> tuple:
    hub = Ellipse(24, 24, 9.5, 9.5, width=5)
    teeth = tuple(Line(24 + 15 * math.cos(math.radians(a)), 24 + 15 * math.sin(math.radians(a)),
                       24 + 19 * math.cos(math.radians(a)), 24 + 19 * math.sin(math.radians(a)), 6)
                  for a in range(0, 360, 45))
    return (hub, *teeth)


_KIND_SQUARE = 26.0
_KIND_SCALE = (CANVAS - 6) / _KIND_SQUARE


def _kind(value: float) -> float:
    return 3 + value * _KIND_SCALE


def _kind_frame() -> RoundedRect:
    return RoundedRect(_kind(1), _kind(1), 24 * _KIND_SCALE, 24 * _KIND_SCALE, 3 * _KIND_SCALE,
                       width=2 * _KIND_SCALE)


def _kind_ring() -> Ellipse:
    return Ellipse(24, 24, 11.4 * _KIND_SCALE, 11.4 * _KIND_SCALE, width=2.5 * _KIND_SCALE)


def _kind_cells(columns_by_row: list[list[int]], across: int, size: float, gap: float) -> tuple:
    width = across * (size + gap) - gap
    height = len(columns_by_row) * (size + gap) - gap
    left, top = (_KIND_SQUARE - width) / 2, (_KIND_SQUARE - height) / 2
    return tuple(RoundedRect(_kind(left + column * (size + gap)), _kind(top + row * (size + gap)),
                             size * _KIND_SCALE, size * _KIND_SCALE, size / 5 * _KIND_SCALE, fill=True)
                 for row, columns in enumerate(columns_by_row) for column in columns)


def _jigsaw_piece() -> Path:
    middle, side, tab = (13.0, 13.0), 11.0, 0.13
    half = side / 2
    corners = [(middle[0] - half, middle[1] - half), (middle[0] + half, middle[1] - half),
               (middle[0] + half, middle[1] + half), (middle[0] - half, middle[1] + half)]
    one_side = [(0.2, 0), (0.5, -tab), (0.5 - tab, tab), (0.5 - 2 * tab, 3 * tab),
                (0.5 + 2 * tab, 3 * tab), (0.5 + tab, tab), (0.5, -tab), (0.8, 0), (1, 0)]
    commands: list[tuple] = [("M", _kind(corners[0][0]) - 3, _kind(corners[0][1]) - 3)]
    for start, end, facing in zip(corners, corners[1:] + corners[:1], (-1, 1, -1, 1), strict=True):
        along = ((end[0] - start[0]) / side, (end[1] - start[1]) / side)
        out = (along[1] * facing, -along[0] * facing)
        handles = [(start[0] + (u * along[0] + v * out[0]) * side,
                    start[1] + (u * along[1] + v * out[1]) * side) for u, v in one_side]
        for a, b, c in zip(handles[::3], handles[1::3], handles[2::3], strict=True):
            commands.append(("C", *(_kind(value) - 3 for value in (*a, *b, *c))))
    commands.append(("Z",))
    return Path(tuple((command, *(value + 3 for value in numbers)) if command != "Z" else (command,)
                      for command, *numbers in commands))


def _snowflake_struck_out() -> tuple:
    ring = _kind_ring()
    arm, fork_at, branch, branch_angle = 7.4, 5.0, 2.9, 40
    pen = 1.5 * _KIND_SCALE

    def point(degrees: float, reach: float, start=(13.0, 13.0)):
        return (start[0] + math.cos(math.radians(degrees)) * reach,
                start[1] + math.sin(math.radians(degrees)) * reach)

    def stick(start, end, width=pen):
        return Line(_kind(start[0]), _kind(start[1]), _kind(end[0]), _kind(end[1]), width)

    arms = [stick(point(degrees + 180, arm), point(degrees, arm)) for degrees in (90, 30, 150)]
    for degrees in range(90, 450, 60):
        fork = point(degrees, fork_at)
        arms += [stick(fork, point(degrees + side * branch_angle, branch, fork)) for side in (-1, 1)]
    radius = 11.4
    slash = stick(point(225, radius), point(45, radius), 2.5 * _KIND_SCALE)
    return (ring, *arms, slash)


_RAISED_TRIANGLE = Polygon(((24, 7), (43, 40), (5, 40)), fill=False, width=4.5)


ICONS: dict[str, tuple] = {
    "broken_image": _torn_photo(),
    "bolt": (
        Polygon(((34, 6), (28.5, 22.5), (36, 22.5), (14.5, 42), (20, 27.5), (12, 27.5))),
    ),
    "chart": (
        RoundedRect(10, 26, 7, 12, 2, fill=True),
        RoundedRect(20.5, 11, 7, 27, 2, fill=True),
        RoundedRect(31, 19, 7, 19, 2, fill=True),
        Line(7, 42, 41, 42, 3.4),
    ),
    "check": (
        Polyline(((10, 25), (19, 35), (38, 13)), 5.5),
    ),
    "arrow_left": _arrow(pointing_left=True),
    "arrow_right": _arrow(pointing_left=False),
    "arrow_up": _turned_a_quarter(_arrow(pointing_left=True)),
    "chevron_down": _turned_a_quarter(_chevron(pointing_left=False)),
    "chevron_left": _chevron(pointing_left=True),
    "chevron_right": _chevron(pointing_left=False),
    "clock": (
        Ellipse(24, 24, 15, 15),
        Line(24, 24, 24, 13),
        Line(24, 24, 33, 24),
    ),
    "chevron_up": _turned_a_quarter(_chevron(pointing_left=True)),
    "chevrons_left": _double_chevron(pointing_left=True),
    "chevrons_right": _double_chevron(pointing_left=False),
    "circle": (Ellipse(24, 24, 17, 17),),
    "circle_slash": (Ellipse(24, 24, 18, 18, width=4.5), Line(11.3, 11.3, 36.7, 36.7, 4.5)),
    "clip_to_scene": _clip_scene_jump(to_scene=True),
    "compilation": _compilation(),
    "control_off": _control_off(),
    "copy": _copy(),
    "crown": (
        Polygon(((9, 33), (6, 13), (16, 22), (24, 8), (32, 22), (42, 13), (39, 33)),
                fill=False, width=4),
        Line(9, 40, 39, 40, 4),
    ),
    "cross": (
        Line(11, 11, 37, 37, 5.5),
        Line(37, 11, 11, 37, 5.5),
    ),
    "database": _database(),
    "delta": (_RAISED_TRIANGLE,),
    "disc": (Ellipse(24, 24, 21, 21, fill=True),),
    "enhance_filter": _enhance_filter(),
    "favorite_filter": _favorite_filter(),
    "enlarge": (
        Polyline(((8, 19), (8, 8), (19, 8))), Polyline(((29, 8), (40, 8), (40, 19))),
        Polyline(((40, 29), (40, 40), (29, 40))), Polyline(((19, 40), (8, 40), (8, 29))),
    ),
    "error": (Ellipse(24, 24, 18, 18, width=4), Line(18, 18, 30, 30, 4.5), Line(30, 18, 18, 30, 4.5)),
    "expand_horizontal": _expand_horizontal(),
    "export": (
        Polyline(((9, 27), (9, 39), (39, 39), (39, 27)), 4),
        Line(24, 31, 24, 9, 4.5),
        Polyline(((15, 17), (24, 8), (33, 17)), 4.5),
    ),
    "external_link": (
        Polyline(((20, 10), (10, 10), (10, 38), (38, 38), (38, 28)), 3.6),
        Line(23, 25, 37, 11, 3.6),
        Polyline(((27, 10), (38, 10), (38, 21)), 3.6),
    ),
    "flat_2d": _flat_2d(),
    "filter": (Polygon(((8, 10), (40, 10), (28, 25), (28, 38), (20, 42), (20, 25)),
                       fill=False, width=4),),
    "flick": _one_wave_from_trough_to_trough(),
    "flip_ends": _flip_ends(),
    "flask": (
        Polyline(((19, 8), (19, 18), (9, 38), (39, 38), (29, 18), (29, 8))),
        Line(16, 8, 32, 8),
        Polygon(((14, 29), (34, 29), (38, 36), (10, 36))),
    ),
    "folder": (
        Polyline(((8, 39), (8, 12), (20, 12), (24, 18), (40, 18), (40, 39), (8, 39))),
    ),
    "film": _film(),
    "full": _clip_on_the_timeline(_TIMELINE.x2),
    "grid": (_kind_frame(), *_kind_cells([[0, 1, 2, 3]] * 4, 4, 3.2, 1.4)),
    "headset": _headset(),
    "human": (
        Ellipse(24, 10, 5.5, 5.5, fill=True),
        Line(24, 17, 24, 30),
        Polyline(((13, 26), (24, 20), (35, 26))),
        Polyline(((15, 42), (24, 30), (33, 42))),
    ),
    "info": (Ellipse(24, 24, 18, 18, width=4), Line(24, 22, 24, 33, 5), Ellipse(24, 15.5, 2.8, 2.8, fill=True)),
    "jigsaw": (_kind_frame(), _jigsaw_piece()),
    LANDSCAPE: (_LYING_DOWN_FRAME,),
    "latest": _calendar(),
    "funscript_jump": _funscript_jump(),
    "log": (
        RoundedRect(10, 5, 28, 38, 4, width=3.6),
        Line(17, 16, 31, 16, 3.6),
        Line(17, 24, 31, 24, 3.6),
        Line(17, 32, 26, 32, 3.6),
    ),
    "lock": _lock(open_=False),
    "loop": _loop(),
    "monitor": _monitor(),
    "moon": _crescent(),
    "more": (Ellipse(10, 24, 4.5, 4.5, fill=True), Ellipse(24, 24, 4.5, 4.5, fill=True),
             Ellipse(38, 24, 4.5, 4.5, fill=True)),
    "more_vertical": (Ellipse(24, 10, 4.5, 4.5, fill=True), Ellipse(24, 24, 4.5, 4.5, fill=True),
                      Ellipse(24, 38, 4.5, 4.5, fill=True)),
    "mic": (
        RoundedRect(18, 6, 12, 21, 6, fill=True),
        Arc(11, 11, 26, 26, 200, 140),
        Line(24, 37, 24, 42),
        Line(17, 42, 31, 42),
    ),
    "pair_in_circle": (_kind_ring(), *_kind_cells([[1, 3]], 5, 3, 0.6)),
    "park": _park(),
    "photo": (
        RoundedRect(8, 12, 32, 24, 4, width=3.4),
        Ellipse(17, 21, 3.2, 3.2, fill=True),
        Polygon(((11, 34), (22, 22), (37, 34))),
    ),
    "play": (Polygon(((15, 8), (15, 40), (39, 24)), round_radius=3),),
    "pencil": (
        Polygon(((8, 40), (12, 29), (31, 10), (38, 17), (19, 36)), fill=False, width=4),
        Line(27, 14, 34, 21, 4),
    ),
    "pause": (
        RoundedRect(13, 7, 8.5, 34, 3.5, fill=True),
        RoundedRect(26.5, 7, 8.5, 34, 3.5, fill=True),
    ),
    "power": _power(),
    "cells_in_circle": (_kind_ring(), *_kind_cells([[1, 3], [0, 1, 2, 3, 4], [1, 3]], 5, 3, 0.6)),
    "minus": (Line(24 - _PLUS_REACH, 24, 24 + _PLUS_REACH, 24, _PLUS_BAR),),
    "plus": (
        Line(24, 24 - _PLUS_REACH, 24, 24 + _PLUS_REACH, _PLUS_BAR),
        Line(24 - _PLUS_REACH, 24, 24 + _PLUS_REACH, 24, _PLUS_BAR),
    ),
    "plus_outline": _plus_outline(),
    PORTRAIT: (_UPRIGHT_FRAME,),
    "portrait_and_landscape": (_UPRIGHT_FRAME, _LYING_DOWN_FRAME),
    "portrait_beside_landscape": _upright_beside_lying_down(),
    "portrait_cut_from_landscape": _upright_cut_from_lying_down(),
    "question": _question(),
    "redo_arrow": _history_arrow(forward=True),
    "regenerate_corner": _REGENERATE_CORNER,
    "release": _release(),
    "reset": _reset(),
    "restart": _restart(),
    "reticle": _reticle(),
    "retract": _retract(),
    "save": (
        Polygon(((8, 8), (33, 8), (40, 15), (40, 40), (8, 40)), fill=False, width=4),
        Polyline(((16, 8), (16, 17), (30, 17), (30, 8)), 3.6),
        RoundedRect(14, 25, 20, 15, 2, width=3.6),
    ),
    "scene_to_clip": _clip_scene_jump(to_scene=False),
    "shield": _shield(),
    "clips": _clip_on_the_timeline(_CLIPS_END),
    "screen_arrow_down": _screen_arrow_down(),
    "settings": _cog(),
    "shuffle": _shuffle(),
    "slideshow": (
        RoundedRect(8, 11, 32, 26, 4),
        Polygon(((20, 16), (20, 32), (33, 24))),
    ),
    "snowflake_struck_out": _snowflake_struck_out(),
    "speaker": (
        Polygon(((7, 18), (14, 18), (22, 9), (22, 39), (14, 30), (7, 30))),
        Arc(23, 16, 12, 16, -70, 140, 4.5),
        Arc(25, 8, 18, 32, -70, 140, 4.5),
    ),
    "speaker_off": (
        Polygon(((7, 18), (14, 18), (22, 9), (22, 39), (14, 30), (7, 30))),
        Line(29, 19, 39, 29, 4.5),
        Line(39, 19, 29, 29, 4.5),
    ),
    "star": _star(filled=True),
    "star_outline": _star(filled=False),
    "star_ring": _star_ring(),
    "stop": (RoundedRect(9, 9, 30, 30, 4, fill=True),),
    "tag": (Polygon(((9, 9), (25, 9), (41, 25), (25, 41), (9, 25)), fill=False, width=4),
            Ellipse(17, 17, 3, 3, fill=True)),
    "thumbs_up": (_THUMBS_UP,),
    "trash": (
        Line(9, 15, 39, 15),
        Polyline(((18, 15), (18, 9), (30, 9), (30, 15))),
        Polyline(((13, 15), (16, 41), (32, 41), (35, 15))),
        Line(20, 21, 21, 36),
        Line(28, 21, 27, 36),
    ),
    "undo_arrow": _history_arrow(forward=False),
    "unlock": _lock(open_=True),
    "versions": _versions(),
    "vr_hemisphere": _vr_hemisphere(),
    "warning": (_RAISED_TRIANGLE, Line(24, 18, 24, 28, 5), Ellipse(24, 34.5, 2.8, 2.8, fill=True)),
    "wave": (
        Arc(_WAVE_LEFT, _WAVE_CREST, _HALF_A_WAVE_WIDE, _A_WAVE_TALL, 0, 180),
        Arc(_WAVE_HALFWAY, _WAVE_CREST, _HALF_A_WAVE_WIDE, _A_WAVE_TALL, 180, 180),
    ),
    "wave_reverse_sawtooth": _wave_through(
        _LEFT_TROUGH, _LEFT_CREST, _HALFWAY_TROUGH, _HALFWAY_CREST, _RIGHT_TROUGH),
    "wave_sawtooth": _wave_through(
        _LEFT_TROUGH, _HALFWAY_CREST, _HALFWAY_TROUGH, _RIGHT_CREST, _RIGHT_TROUGH),
    "wave_square": _wave_through(
        _LEFT_LEVEL, _LEFT_CREST, _HALFWAY_CREST, _HALFWAY_TROUGH, _RIGHT_TROUGH, _RIGHT_LEVEL),
    "wave_triangle": _wave_through(
        _LEFT_LEVEL, ((_WAVE_LEFT + _WAVE_HALFWAY) / 2, _WAVE_CREST),
        ((_WAVE_HALFWAY + _WAVE_RIGHT) / 2, _WAVE_TROUGH), _RIGHT_LEVEL),
    "working": (Arc(7, 7, 34, 34, 90, 270),),
}


def icon_names() -> tuple[str, ...]:
    return tuple(sorted(ICONS))


_log = logging.getLogger(__name__)
_named_in_the_log: set[str] = set()


def shapes_of(name: str) -> tuple:
    if name in ICONS:
        return ICONS[name]
    if name not in _named_in_the_log:
        _named_in_the_log.add(name)
        _log.warning("shared_ui has no icon named %r, so its button shows the stand-in", name)
    return STAND_IN


_WHY_IT_WEARS_THE_STAND_IN = ("This button's icon is missing from this version of the app.\n"
                              "Updating the app brings it back.")


def tooltip_for(icon: str, tooltip: str) -> str:
    if icon in ICONS:
        return tooltip
    return "\n".join(line for line in (tooltip, _WHY_IT_WEARS_THE_STAND_IN) if line)
