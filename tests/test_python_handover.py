from __future__ import annotations

import os
import subprocess
import sys
import threading

from shared_ui.python_handover import asking_for_python_at_once

STEPS_OF_A_THREAD_LEFT_WAITING = 20_000


def steps_another_thread_computes_per_file_look(looks: int) -> float:
    stop = threading.Event()
    steps = [0]

    def compute():
        while not stop.is_set():
            steps[0] += 1

    computing = threading.Thread(target=compute, daemon=True)
    computing.start()
    try:
        for _ in range(looks):
            os.stat(__file__)
        return steps[0] / looks
    finally:
        stop.set()
        computing.join()


def test_a_file_look_waits_on_no_thread_that_is_computing():
    with asking_for_python_at_once():
        steps = steps_another_thread_computes_per_file_look(100)

    assert steps < STEPS_OF_A_THREAD_LEFT_WAITING


def test_the_program_hands_python_between_threads_as_before_once_it_is_done():
    before = sys.getswitchinterval()

    with asking_for_python_at_once():
        pass

    assert sys.getswitchinterval() == before


def test_a_program_without_windows_asks_for_python_at_once_without_loading_qt():
    loaded = subprocess.run(
        [sys.executable, "-c",
         "import sys; import shared_ui.python_handover; "
         "print(sorted(name for name in sys.modules if name.startswith('PySide6')))"],
        capture_output=True, text=True, check=True)

    assert loaded.stdout.strip() == "[]"
