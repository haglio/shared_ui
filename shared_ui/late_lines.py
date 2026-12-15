from __future__ import annotations

from datetime import UTC, datetime

LATE_AFTER_S = 0.1
A_MINUTE_S = 60.0


def clock_time(on_the_wall: float) -> str:
    return datetime.fromtimestamp(on_the_wall, UTC).astimezone().strftime("%H:%M:%S.%f")[:-3]


class LateMinute:
    def __init__(self, what: str, lines_a_minute: int) -> None:
        self._what = what
        self._lines_a_minute = lines_a_minute
        self._lasted: list[float] = []

    def announced(self) -> str:
        return (f"{self._what}: each over {LATE_AFTER_S:.1f} s is written, "
                f"{self._lines_a_minute} a minute at most, and a minute that had one ends in a "
                f"line summing them up")

    def any(self) -> bool:
        return bool(self._lasted)

    def written_by_itself(self, lasted: float) -> bool:
        self._lasted.append(lasted)
        return len(self._lasted) <= self._lines_a_minute

    def summed_up(self, over_s: float = A_MINUTE_S) -> str:
        lasted, self._lasted = self._lasted, []
        return (f"{self._what} over {over_s:.0f} s: {len(lasted)}, {sum(lasted):.2f} s in all, "
                f"worst {max(lasted):.2f} s, {max(0, len(lasted) - self._lines_a_minute)} "
                f"not written one by one")
