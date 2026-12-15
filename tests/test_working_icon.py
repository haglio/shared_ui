from __future__ import annotations

from PySide6.QtCore import QAbstractAnimation, QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap

from shared_ui.colors import TEXT_SECONDARY
from shared_ui.icons import icon_pixmap
from shared_ui.working_icon import WorkingIcon

_SIZE = 16


def _turned_to(degrees: float) -> WorkingIcon:
    icon = WorkingIcon()
    icon.setCurrentTime(round(degrees / 360 * icon.duration()))
    return icon


def _shown(icon: WorkingIcon):
    return icon.icon(_SIZE).pixmap(_SIZE, _SIZE).toImage()


def test_it_turns_once_a_second_for_as_long_as_the_work_goes_on():
    icon = WorkingIcon()

    icon.start()

    assert (icon.state(), icon.duration(), icon.loopCount()) == (
        QAbstractAnimation.State.Running, 1000, -1)
    icon.stop()


def test_before_any_turn_it_is_the_working_icon_in_gray():
    assert _shown(WorkingIcon()) == icon_pixmap("working", _SIZE, TEXT_SECONDARY).toImage()


def test_a_quarter_turn_shows_the_icon_a_quarter_turn_round():
    assert _shown(_turned_to(90)) != _shown(_turned_to(0))


def test_it_is_drawn_inside_the_box_it_is_given_and_nowhere_else():
    page = QPixmap(3 * _SIZE, _SIZE)
    page.fill(Qt.GlobalColor.transparent)
    painter = QPainter(page)

    _turned_to(90).draw(painter, QRectF(_SIZE, 0, _SIZE, _SIZE))
    painter.end()

    left, middle, right = (page.copy(n * _SIZE, 0, _SIZE, _SIZE).toImage() for n in range(3))
    assert middle == _shown(_turned_to(90))
    assert left == right == page.copy(0, 0, _SIZE, _SIZE).toImage()
    assert middle != left


def test_drawing_it_leaves_the_painter_as_it_was():
    page = QPixmap(_SIZE, _SIZE)
    painter = QPainter(page)
    before = painter.transform()

    _turned_to(90).draw(painter, QRectF(0, 0, _SIZE, _SIZE))

    assert painter.transform() == before
    painter.end()
