from __future__ import annotations

import json
from urllib.parse import urlparse

from app_support.pcloud.api import PCloud, PCloudRefused
from app_support.pcloud.sign_in import Say, SignedIn, SignInSteps, WithPassword

from shared_ui.pcloud_sign_in import PCLOUDS_API, SignInWindow, window_signing_in_to


def _window(steps: SignInSteps, answers: list, signed: list[str]) -> SignInWindow:
    return SignInWindow(steps, signing_in=lambda *_asked: answers.pop(0), sending_a_code=lambda _by_sms: Say("Code sent by SMS."),
                        signed_in=signed.append)


def test_it_asks_for_the_pcloud_email_and_password_alone_until_pcloud_asks_for_a_code():
    window = _window(SignInSteps(), [], [])

    assert (window.code.isHidden(), window.by_sms.isHidden(), window.log_in.isEnabled()) == (True, True, False)


def test_a_sign_in_pcloud_takes_keeps_the_login_and_closes_the_window():
    signed: list[str] = []
    window = _window(SignInSteps(), [SignedIn("made-up-login")], signed)
    window.email.setText("jane@example.test")
    window.password.setText("made up secret")

    window.log_in.click()

    assert (signed, window.result()) == (["made-up-login"], SignInWindow.DialogCode.Accepted)


def test_a_challenge_shows_the_code_box_the_send_buttons_and_what_pcloud_said():
    steps = SignInSteps()
    window = _window(steps, [], [])
    said = steps.refused(PCloudRefused("login", 2297, "made-up", token="made-up-challenge", has_devices=False), steps.attempt(""))
    window.email.setText("jane@example.test")
    window.password.setText("made up secret")

    window.say(said)

    assert (window.code.isHidden(), window.by_sms.isHidden(), window.to_other_apps.isEnabled(), window.problem.text()) == (
        False, False, False, said.words)


def _pcloud(asked: list[str], *, answers_a_send: bytes = b'{"result": 0}') -> PCloud:
    def get(url: str) -> bytes:
        asked.append(urlparse(url).path)
        return answers_a_send

    return PCloud("pcloud.test", auth="", get=get, post=lambda _url, _form: b'{"result": 0, "auth": "made-up-login"}')


def _challenged(window: SignInWindow) -> SignInWindow:
    window.say(window.steps.refused(
        PCloudRefused("login", 2297, "made-up", token="made-up-challenge", has_devices=True), WithPassword()))
    return window


def test_a_sign_in_pcloud_refuses_shows_what_pcloud_said_and_stays_open():
    signed: list[str] = []
    window = _window(SignInSteps(), [Say("Log in failed.")], signed)
    window.email.setText("jane@example.test")
    window.password.setText("made up secret")

    window.log_in.click()

    assert (signed, window.problem.text(), window.result()) == ([], "Log in failed.", SignInWindow.DialogCode.Rejected)


def test_the_window_a_computer_signs_in_with_keeps_the_login_in_the_file_it_is_given(tmp_path):
    window = window_signing_in_to(_pcloud([]), tmp_path / "pcloud_login.json")
    window.email.setText("jane@example.test")
    window.password.setText("made up secret")

    window.log_in.click()

    assert json.loads((tmp_path / "pcloud_login.json").read_text(encoding="utf-8")) == {
        "api_host": PCLOUDS_API, "auth": "made-up-login"}


def test_each_send_button_asks_pcloud_for_a_code_its_own_way_and_says_where_the_code_went(tmp_path):
    asked: list[str] = []
    window = _challenged(window_signing_in_to(_pcloud(asked), tmp_path / "pcloud_login.json"))

    window.by_sms.click()
    by_sms = window.problem.text()
    window.to_other_apps.click()

    assert (asked, by_sms, window.problem.text()) == (
        ["/tfa_sendcodeviasms", "/tfa_sendcodeviasysnotification"], "Code sent by SMS.",
        "Code sent — check the pCloud app on your other machines.")


def test_a_code_pcloud_refuses_to_send_shows_what_pcloud_said(tmp_path):
    pcloud = _pcloud([], answers_a_send=b'{"result": 2000, "error": "made-up refusal"}')
    window = _challenged(window_signing_in_to(pcloud, tmp_path / "pcloud_login.json"))

    window.by_sms.click()

    assert window.problem.text() == "pCloud refused tfa_sendcodeviasms: made-up refusal (2000)"
