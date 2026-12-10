from __future__ import annotations

import threading
from pathlib import Path
from unittest.mock import patch

import pytest
from app_support import copyable_alert
from app_support.copyable_alert import COPY_TIP
from app_support.testing import app_id_already_claimed, app_id_claimed
from app_support.work_on_this import WorkOnThis
from PySide6.QtCore import QMargins, QPoint, QRect, Qt, QThread, QTimer, QUrl
from PySide6.QtGui import QColor, QFontMetrics, QIcon, QPalette, QPixmap, QTextDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton

from shared_ui.alert import (
    ACTED,
    DISMISSED,
    ICON_SIZE,
    MESSAGE_WIDTH_MAX,
    MESSAGE_WIDTH_MIN,
    WORK_ON_THIS_TIP,
    AlertDialog,
    Level,
    Link,
    icon_pixmap_for,
    show_alert,
    show_error,
    show_warning,
    warn_offering,
)
from shared_ui.chrome import family_stylesheet
from shared_ui.colors import (
    BG_BUTTON,
    BG_TERTIARY,
    BLUE,
    RED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    YELLOW,
    hovered,
)
from shared_ui.fonts import SIZE_BODY, make_font
from shared_ui.icons import icon_pixmap
from shared_ui.spacing import GAP_DIALOG, GAP_MEDIUM, MARGIN_DIALOG
from shared_ui.testing import ground

EXAMPLE_APPS_CHECKOUT = WorkOnThis("Example App", Path("C:/made up/example"))


def test_the_dialog_carries_the_title_and_the_message():
    dlg = AlertDialog("Example App", "The scene file could not be read.")

    assert dlg.windowTitle() == "Example App"
    assert "The scene file could not be read." in [
        label.text() for label in dlg.findChildren(QLabel)
    ]


def test_a_folder_name_in_backticks_in_the_message_is_set_in_the_code_font():
    dlg = AlertDialog("Example App", "Videos in `1_sorted` do not match.")

    body = next(label for label in dlg.findChildren(QLabel) if "1_sorted" in label.text())
    document = QTextDocument()
    document.setHtml(body.text())
    assert document.toPlainText() == "Videos in 1_sorted do not match."
    assert body.textFormat() == Qt.TextFormat.RichText


def _click(line: QLabel) -> None:
    QTest.mouseClick(line, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(4, line.height() // 2))


def test_a_link_under_the_message_opens_the_folder_it_names(tmp_path):
    folder = tmp_path / "scene one & two"
    dlg = AlertDialog("Example App", "The script matches no video.",
                      links=[Link("Open its folder", folder)])
    line, = [label for label in dlg.findChildren(QLabel) if "Open its folder" in label.text()]

    with patch("shared_ui.alert.QDesktopServices") as desktop:
        dlg.show()
        QTest.qWaitForWindowExposed(dlg)
        _click(line)
        dlg.close()

    desktop.openUrl.assert_called_once_with(QUrl.fromLocalFile(str(folder)))


def test_a_link_reads_as_written_even_where_it_looks_like_markup(tmp_path):
    written = "scene <one> & two.funscript"
    dlg = AlertDialog("Example App", "Nothing to do.", links=[Link(written, tmp_path)])

    line, = [label for label in dlg.findChildren(QLabel)
             if label.textFormat() == Qt.TextFormat.RichText]
    shown = QTextDocument()
    shown.setHtml(line.text())
    assert shown.toPlainText() == written


def test_a_long_link_wraps_in_the_message_column_rather_than_widening_the_dialog(tmp_path):
    long_name = " ".join(["a-fairly-long-file-name.funscript"] * 10)
    dlg = AlertDialog("Example App", "Nothing to do.", links=[Link(long_name, tmp_path)])

    assert dlg.sizeHint().width() <= 600


def test_a_link_wears_the_familys_blue_in_an_app_that_never_set_the_familys_palette(tmp_path):
    dlg = AlertDialog("Example App", "Nothing to do.", links=[Link("Open its folder", tmp_path)])

    line, = [label for label in dlg.findChildren(QLabel) if "Open its folder" in label.text()]
    assert line.palette().color(QPalette.ColorRole.Link) == BLUE


def test_the_links_sit_a_family_gap_under_the_message(tmp_path):
    dlg = AlertDialog("Example App", "Nothing to do.", links=[Link("Open its folder", tmp_path)])

    said = dlg.layout().itemAt(0).layout()
    column = said.itemAt(1).layout()
    assert column.spacing() == GAP_MEDIUM


def test_a_link_is_set_in_the_body_font_the_message_wears(tmp_path):
    dlg = AlertDialog("Example App", "Nothing to do.",
                      links=[Link("Open its folder", tmp_path)])

    line, = [label for label in dlg.findChildren(QLabel) if "Open its folder" in label.text()]
    assert line.font() == make_font(size=SIZE_BODY)


def test_the_dialog_wears_the_familys_ground_and_text_colors():
    dlg = AlertDialog("Example App", "The scene file could not be read.")

    style = dlg.styleSheet()
    assert BG_TERTIARY.name() in style
    assert TEXT_SECONDARY.name() in style
    assert TEXT_PRIMARY.name() in style
    assert BG_BUTTON.name() in style


def test_a_button_under_the_pointer_sits_one_step_lighter_than_at_rest(pointer):
    dlg = AlertDialog("Example App", "Nothing to do.")
    dlg.move(QApplication.primaryScreen().geometry().center())
    dlg.show()
    QApplication.processEvents()
    button = _ok(dlg)
    pointer.off(button)
    at_rest = ground(button)
    pointer.on(button)
    under_the_pointer = ground(button)
    dlg.close()

    assert under_the_pointer == hovered(QColor(at_rest)).name()


def test_the_ok_button_closes_the_dialog_and_says_what_the_caller_asked():
    dlg = AlertDialog("Example App", "Nothing to do.", button_text="Got it")

    button = _ok(dlg)
    assert button.text() == "Got it"

    button.click()
    assert dlg.result() == QDialog.DialogCode.Accepted


def test_the_button_says_ok_when_the_caller_does_not_care():
    dlg = AlertDialog("Example App", "Nothing to do.")

    button = _ok(dlg)
    assert button.text() == "OK"


def _buttons_left_to_right(dlg: AlertDialog) -> list[QPushButton]:
    row = dlg.layout().itemAt(1).layout()
    return [row.itemAt(i).widget() for i in range(row.count()) if row.itemAt(i).widget()]


def _ok(dlg: AlertDialog) -> QPushButton:
    ok, = [button for button in dlg.findChildren(QPushButton) if button.isDefault()]
    return ok


def test_a_dismissible_alert_offers_dismiss_to_the_right_of_ok():
    dlg = AlertDialog("Example App", "The drive is nearly full.", dismissible=True)

    assert [button.text() for button in _buttons_left_to_right(dlg)] == ["Copy error message", "OK", "Dismiss"]


def test_dismiss_closes_the_dialog_as_dismissed_rather_than_as_ok():
    dlg = AlertDialog("Example App", "The drive is nearly full.", dismissible=True)
    *_, dismiss = _buttons_left_to_right(dlg)

    dismiss.click()

    assert dlg.result() == DISMISSED


def test_dismiss_is_set_in_the_body_font_ok_wears():
    dlg = AlertDialog("Example App", "The drive is nearly full.", dismissible=True)
    *_, ok, dismiss = _buttons_left_to_right(dlg)

    assert dismiss.font() == ok.font() == make_font(size=SIZE_BODY)


def test_a_warning_offering_an_action_shows_it_left_of_dismiss_and_enter_presses_dismiss():
    dlg = AlertDialog("Example App", "Another copy is running.", level=Level.WARNING,
                      button_text="Dismiss", action="End other and retry")

    assert [button.text() for button in _buttons_left_to_right(dlg)] == ["End other and retry", "Dismiss"]
    assert _ok(dlg).text() == "Dismiss"


def test_enter_on_a_warning_offering_an_action_closes_it_as_dismissed_without_acting():
    dlg = AlertDialog("Example App", "Another copy is running.", level=Level.WARNING,
                      button_text="Dismiss", action="End other and retry")
    dlg.show()
    QApplication.processEvents()

    QTest.keyClick(dlg, Qt.Key.Key_Return)
    closed_as = (dlg.isVisible(), dlg.result())
    dlg.close()

    assert closed_as == (False, QDialog.DialogCode.Accepted)


def test_the_action_closes_the_dialog_as_acted_on():
    dlg = AlertDialog("Example App", "Another copy is running.", level=Level.WARNING,
                      button_text="Dismiss", action="End other and retry")
    action, _dismiss = _buttons_left_to_right(dlg)

    action.click()

    assert dlg.result() == ACTED


def test_the_action_is_set_in_the_body_font_dismiss_wears():
    dlg = AlertDialog("Example App", "Another copy is running.", level=Level.WARNING,
                      button_text="Dismiss", action="End other and retry")
    action, dismiss = _buttons_left_to_right(dlg)

    assert action.font() == dismiss.font() == make_font(size=SIZE_BODY)


@pytest.mark.parametrize(
    ("closed_with", "acted"),
    [
        (ACTED, True),
        (QDialog.DialogCode.Accepted.value, False),
        (QDialog.DialogCode.Rejected.value, False),
    ],
)
def test_warn_offering_says_whether_the_person_chose_the_action(closed_with, acted, tmp_path):
    icon = tmp_path / "app.png"
    with patch("shared_ui.alert.AlertDialog") as dialog:
        dialog.return_value.exec.return_value = closed_with
        answer = warn_offering("Example App", "Another copy is running.", action="End other and retry", icon=icon)

    assert answer is acted
    dialog.assert_called_once_with("Example App", "Another copy is running.", level=Level.WARNING, icon=icon,
                                   button_text="Dismiss", action="End other and retry")


def test_the_message_and_the_button_are_set_in_the_familys_body_font():
    dlg = AlertDialog("Example App", "Nothing to do.")

    button = _ok(dlg)
    message, = [lbl for lbl in dlg.findChildren(QLabel) if lbl.text()]

    assert message.font() == make_font(size=SIZE_BODY)
    assert button.font() == make_font(size=SIZE_BODY)


def test_a_long_message_wraps_rather_than_stretching_off_the_screen():
    dlg = AlertDialog("Example App", " ".join(["a-fairly-long-file-name.mp4"] * 40))

    assert dlg.sizeHint().width() <= 600


def test_the_message_column_has_a_floor_as_well_as_a_ceiling():
    dlg = AlertDialog("Example App", "Nothing to do.")

    body, = [lbl for lbl in dlg.findChildren(QLabel) if lbl.text()]
    assert body.minimumWidth() == MESSAGE_WIDTH_MIN
    assert body.maximumWidth() == MESSAGE_WIDTH_MAX


def _lines_at(label: QLabel, width: int) -> int:
    metrics = QFontMetrics(label.font())
    laid_out = metrics.boundingRect(QRect(0, 0, width, 10_000), Qt.TextFlag.TextWordWrap, label.text())
    return laid_out.height() // metrics.lineSpacing()


def test_the_column_s_floor_keeps_a_message_that_fits_it_from_breaking_over_more_lines():
    dlg = AlertDialog("Example App", "The broker has nothing to do until the next job is queued.")
    dlg.show()
    QApplication.processEvents()

    body, = [lbl for lbl in dlg.findChildren(QLabel) if lbl.text()]
    as_laid_out, at_the_floor = _lines_at(body, body.width()), _lines_at(body, MESSAGE_WIDTH_MIN)
    dlg.close()
    assert at_the_floor > 1
    assert as_laid_out <= at_the_floor


@pytest.mark.parametrize(
    ("level", "drawn", "ink"),
    [
        (Level.ERROR, "error", RED),
        (Level.WARNING, "warning", YELLOW),
        (Level.INFO, "info", BLUE),
    ],
)
def test_the_level_picks_the_family_icon_beside_the_message(level, drawn, ink):
    dlg = AlertDialog("Example App", "Nothing to do.", level=level)

    icon, = [lbl for lbl in dlg.findChildren(QLabel) if not lbl.text()]
    assert icon.pixmap().toImage() == icon_pixmap(drawn, ICON_SIZE, ink).toImage()
    assert icon_pixmap_for(level, ICON_SIZE).toImage() == icon.pixmap().toImage()


def test_the_dialog_wears_the_apps_own_icon(tmp_path):
    # Windows takes a dialog's taskbar button from its window icon, so without one the alert
    # shows under the python interpreter's.
    icon = tmp_path / "app.png"
    drawn = QPixmap(16, 16)
    drawn.fill(BLUE)
    drawn.save(str(icon))

    dlg = AlertDialog("Example App", "Nothing to do.", icon=icon)

    assert not dlg.windowIcon().isNull()


def _taskbar_identity_claimed_by_an_alert(icon, *, already_claimed: str | None) -> list[str]:
    claimed = []
    with app_id_already_claimed(already_claimed), app_id_claimed(side_effect=claimed.append):
        AlertDialog("Example App", "Nothing to do.", icon=icon)
    return claimed


def test_an_alert_whose_app_claimed_no_taskbar_identity_claims_one_so_its_button_wears_the_icon(tmp_path):
    # Unclaimed, Windows draws the taskbar button with the icon of the program running the
    # window, the python interpreter, whatever icon the window wears.
    icon = tmp_path / "app.ico"

    assert _taskbar_identity_claimed_by_an_alert(icon, already_claimed=None) == [
        copyable_alert.taskbar_identity(str(icon))]


def test_an_alert_leaves_the_taskbar_identity_its_app_claimed(tmp_path):
    assert _taskbar_identity_claimed_by_an_alert(tmp_path / "app.ico", already_claimed="Example.App") == []


def test_an_alert_with_no_icon_of_its_apps_claims_no_taskbar_identity():
    assert _taskbar_identity_claimed_by_an_alert(None, already_claimed=None) == []


def test_the_dialog_wears_an_icon_the_app_has_already_drawn():
    drawn = QPixmap(16, 16)
    drawn.fill(BLUE)

    dlg = AlertDialog("Example App", "Nothing to do.", icon=QIcon(drawn))

    assert dlg.windowIcon().pixmap(16, 16).toImage().pixelColor(8, 8) == BLUE


def test_the_alert_opens_in_front_of_whatever_the_user_is_looking_at():
    # Windows gives a process launched hidden from a shortcut no claim on the foreground, so an
    # alert opening under the window in front would look like a silent crash.
    dlg = AlertDialog("Example App", "Nothing to do.")

    assert dlg.windowFlags() & Qt.WindowType.WindowStaysOnTopHint


def test_show_alert_opens_the_dialog_the_caller_described(tmp_path):
    icon = tmp_path / "app.png"
    links = [Link("Open its folder", tmp_path)]
    with patch("shared_ui.alert.AlertDialog") as dialog:
        show_alert(
            "Example App",
            "Nothing to do.",
            level=Level.WARNING,
            icon=icon,
            button_text="Got it",
            links=links,
        )

    dialog.assert_called_once_with(
        "Example App", "Nothing to do.", level=Level.WARNING, icon=icon, button_text="Got it", links=links,
    )
    dialog.return_value.exec.assert_called_once_with()


@pytest.mark.parametrize(
    ("closed_with", "dismissed"),
    [
        (DISMISSED, True),
        (QDialog.DialogCode.Accepted.value, False),
        (QDialog.DialogCode.Rejected.value, False),
    ],
)
def test_show_alert_says_whether_the_person_dismissed_it(closed_with, dismissed):
    with patch("shared_ui.alert.AlertDialog") as dialog:
        dialog.return_value.exec.return_value = closed_with
        answer = show_alert("Example App", "The drive is nearly full.", dismissible=True)

    assert answer is dismissed
    assert dialog.call_args.kwargs["dismissible"] is True


def test_show_alert_builds_a_qapplication_for_a_dying_process_or_command_line_tool_that_has_none():
    with (
        patch("shared_ui.alert.AlertDialog"),
        patch("shared_ui.alert.the_application") as application,
    ):
        application.return_value.thread.return_value = QThread.currentThread()
        show_alert("Example App", "Nothing to do.")

    application.assert_called_once_with(QApplication, [])


def _show_alert_from_a_worker_thread(qapp, dialog_class, **kwargs) -> list[bool]:
    answers = []
    finished = threading.Event()

    def raise_it():
        try:
            answers.append(show_alert("Example App", "Nothing to do.", **kwargs))
        finally:
            finished.set()

    worker = threading.Thread(target=raise_it)
    watchdog = QTimer()
    watchdog.setInterval(20)
    watchdog.timeout.connect(lambda: finished.is_set() and qapp.quit())

    with patch("shared_ui.alert.AlertDialog", dialog_class):
        QTimer.singleShot(0, worker.start)
        QTimer.singleShot(10_000, qapp.quit)
        watchdog.start()
        qapp.exec()
        watchdog.stop()
        worker.join(timeout=10)

    assert not worker.is_alive()
    return answers


def test_an_alert_raised_off_the_gui_thread_still_opens_on_it(qapp):
    opened_on = []

    class RecordingDialog:
        def __init__(self, *_args, **_kwargs):
            pass

        def exec(self):
            opened_on.append(threading.get_ident())
            return QDialog.DialogCode.Accepted.value

    _show_alert_from_a_worker_thread(qapp, RecordingDialog)

    assert opened_on == [threading.get_ident()]


def test_an_alert_raised_off_the_gui_thread_says_whether_it_was_dismissed(qapp):
    class DismissedDialog:
        def __init__(self, *_args, **_kwargs):
            pass

        def exec(self):
            return DISMISSED

    answers = _show_alert_from_a_worker_thread(qapp, DismissedDialog, dismissible=True)

    assert answers == [True]


def test_the_dialog_is_spaced_by_the_familys_dialog_tokens():
    dlg = AlertDialog("Example App", "Nothing to do.")

    margins = dlg.layout().contentsMargins()
    assert margins == QMargins(
        MARGIN_DIALOG, MARGIN_DIALOG, MARGIN_DIALOG, MARGIN_DIALOG)
    assert dlg.layout().spacing() == GAP_DIALOG


def test_work_on_this_opens_its_link_and_closes_the_dialog():
    dlg = AlertDialog("Example App", "The script matches no video.", work_on_this=EXAMPLE_APPS_CHECKOUT)
    work_on_this, = [button for button in _buttons_left_to_right(dlg) if button.text() == "Work on this"]

    with patch("shared_ui.alert.QDesktopServices") as desktop:
        work_on_this.click()

    desktop.openUrl.assert_called_once_with(
        QUrl(EXAMPLE_APPS_CHECKOUT.link("Example App", "The script matches no video.")))
    assert dlg.result() == QDialog.DialogCode.Accepted


def test_work_on_this_sits_left_of_ok_and_wears_the_body_font_ok_wears():
    dlg = AlertDialog("Example App", "The script matches no video.", work_on_this=EXAMPLE_APPS_CHECKOUT)
    _copy, work_on_this, ok = _buttons_left_to_right(dlg)

    assert [work_on_this.text(), ok.text()] == ["Work on this", "OK"]
    assert work_on_this.font() == ok.font()


def test_an_alert_with_nothing_to_work_on_offers_no_work_on_this():
    dlg = AlertDialog("Example App", "Nothing to do.")

    assert [button.text() for button in _buttons_left_to_right(dlg)] == ["Copy error message", "OK"]


def test_a_warning_offers_no_copy_error_message():
    dlg = AlertDialog("Example App", "Your OSR2 is still on.\nTurn it off.", level=Level.WARNING)

    assert [button.text() for button in _buttons_left_to_right(dlg)] == ["OK"]


def test_work_on_this_says_in_its_tooltip_what_pressing_it_does():
    dlg = AlertDialog("Example App", "The script matches no video.", work_on_this=EXAMPLE_APPS_CHECKOUT)
    _copy, work_on_this, _ok = _buttons_left_to_right(dlg)

    assert work_on_this.toolTip() == WORK_ON_THIS_TIP


def test_copy_error_message_puts_the_title_and_the_message_on_the_clipboard_and_leaves_the_window_up():
    dlg = AlertDialog("Example App", "The scene file could not be read.")
    dlg.show()
    copy, = [button for button in _buttons_left_to_right(dlg) if button.text() == "Copy error message"]

    copy.click()
    up = dlg.isVisible()
    dlg.close()

    assert QApplication.clipboard().text() == "Example App\n\nThe scene file could not be read."
    assert up


def test_the_button_shows_the_check_mark_for_a_moment_and_then_offers_to_copy_again_at_the_same_width():
    dlg = AlertDialog("Example App", "The scene file could not be read.")
    copy, _ok = _buttons_left_to_right(dlg)
    width = copy.sizeHint().width()

    copy.click()
    shown = (copy.text(), copy.icon().isNull())
    wide_while_copied = copy.minimumWidth()
    back, = dlg.findChildren(QTimer)
    back.timeout.emit()

    assert (shown, copy.text()) == (("", False), "Copy error message")
    assert wide_while_copied >= width


def test_copy_says_in_its_tooltip_what_pressing_it_does():
    dlg = AlertDialog("Example App", "The scene file could not be read.")
    copy, _ok = _buttons_left_to_right(dlg)

    assert copy.toolTip() == COPY_TIP


def test_the_message_sits_on_the_dialogs_ground_in_an_app_that_dresses_every_widget_in_the_familys():
    app = QApplication.instance()
    worn = app.styleSheet()
    app.setStyleSheet(family_stylesheet())
    try:
        dlg = AlertDialog("Example App", "The scene file could not be read.")
        dlg.show()
        QApplication.processEvents()
        message, = [label for label in dlg.findChildren(QLabel) if label.text()]
        drawn = dlg.grab().toImage()
        past_the_words = message.mapTo(dlg, QPoint(message.width() - 2, message.height() // 2))
        behind_the_message = drawn.pixelColor(past_the_words).name()
        dlg.close()
    finally:
        app.setStyleSheet(worn)

    assert behind_the_message == BG_TERTIARY.name()


def test_an_error_in_the_program_is_the_red_x_window():
    with patch("shared_ui.alert.show_alert") as shown:
        show_error("Example App", "The scene file could not be read.", work_on_this=EXAMPLE_APPS_CHECKOUT)

    assert shown.call_args.kwargs["level"] is Level.ERROR
    assert shown.call_args.kwargs["work_on_this"] == EXAMPLE_APPS_CHECKOUT


def test_a_warning_that_is_part_of_the_apps_normal_use_is_the_yellow_triangle_window():
    with patch("shared_ui.alert.show_alert") as shown:
        show_warning("Example App", "Open a video first.")

    assert shown.call_args.kwargs["level"] is Level.WARNING


@pytest.mark.parametrize("show", [show_error, show_warning])
def test_neither_kind_lets_an_app_choose_its_icon(show):
    with pytest.raises(TypeError):
        show("Example App", "Open a video first.", level=Level.ERROR)


def test_a_warning_offers_no_work_on_this_either():
    with pytest.raises(TypeError):
        show_warning("Example App", "Open a video first.", work_on_this=EXAMPLE_APPS_CHECKOUT)
