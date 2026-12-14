from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager

# Windows times a wait in whole milliseconds, a tick of 15.6 ms unless a program asks for finer,
# and Python rounds a wait under one millisecond down to none. A thread wanting Python back
# from a computing thread waits one switch interval before it asks, so under a millisecond it
# asks at once, where Python's own 5 ms costs a frame for every file look, Qt or GL call.
_ASKS_FOR_PYTHON_AT_ONCE_S = 0.0005


@contextmanager
def asking_for_python_at_once() -> Iterator[None]:
    handed_over_every = sys.getswitchinterval()
    sys.setswitchinterval(_ASKS_FOR_PYTHON_AT_ONCE_S)
    try:
        yield
    finally:
        sys.setswitchinterval(handed_over_every)
