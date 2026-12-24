"""What one day of sensor readings says. A day is 288 readings, one every 5 minutes from midnight, None where missing."""
from dataclasses import dataclass

LOW, HIGH = 70, 180
NIGHT = (0, 72)
MEAL_READINGS = 36
MIN_COVER = 70
CAN_CAUSE_LOWS = ("insulin", "glipizide", "glyburide", "glimepiride", "gliclazide", "repaglinide", "nateglinide",
                  "lantus", "basaglar", "toujeo", "semglee", "levemir", "tresiba", "humalog", "novolog", "admelog", "fiasp", "lyumjev",
                  "apidra", "humulin", "novolin", "glucotrol", "amaryl", "glynase", "prandin")


def clock(index: int) -> str:
    h, m = divmod((index % 288) * 5, 60)
    return f"{h % 12 or 12}:{m:02d} {'am' if h < 12 else 'pm'}"


def at_index(text: str) -> int:
    h, m = text.split(":")
    return (int(h) * 60 + int(m)) // 5


def can_go_low(member: dict) -> bool:
    return any(name in med.lower() for med in member["medicines"] for name in CAN_CAUSE_LOWS)


def low_events(trace: list) -> list[dict]:
    """Runs of at least 15 minutes under 70. A missing reading ends a run."""
    out, start = [], None
    for i, v in enumerate([*trace, None]):
        if v is not None and v < LOW:
            start = i if start is None else start
        elif start is not None:
            if i - start >= 3:
                out.append({"start": start, "minutes": (i - start) * 5, "lowest": min(trace[start:i])})
            start = None
    return out


def longest_gap(trace: list) -> int:
    """Minutes of the longest stretch without readings."""
    best = run = 0
    for v in trace:
        run = run + 1 if v is None else 0
        best = max(best, run)
    return best * 5


@dataclass
class Window:
    name: str
    start: int
    values: list
    cover: float

    @property
    def seen(self) -> list:
        return [v for v in self.values if v is not None]

    @property
    def mean(self) -> float:
        return sum(self.seen) / len(self.seen)

    @property
    def in_range(self) -> float:
        return 100 * sum(LOW <= v <= HIGH for v in self.seen) / len(self.seen)

    @property
    def high(self) -> int:
        return max(self.seen)

    @property
    def low(self) -> int:
        return min(self.seen)

    def when(self, value: int) -> str:
        return clock(self.start + self.values.index(value))


class Day:
    def __init__(self, trace: list, meals: list | None = None):
        self.trace, self.meals = trace, meals or []

    def window(self, name: str) -> Window | None:
        if name == "day":
            a, b, label = 0, 288, "the day"
        elif name == "overnight":
            a, b, label = *NIGHT, "midnight to 6 am"
        else:
            meal = next((m for m in self.meals if m["meal"] == name), None)
            if not meal:
                return None
            a = at_index(meal["at"])
            b, label = min(288, a + MEAL_READINGS), f"the 3 hours after {name}"
        values = self.trace[a:b]
        return Window(label, a, values, 100 * sum(v is not None for v in values) / len(values))

    def rise(self, name: str) -> tuple[float, int] | None:
        """Level before the meal (mean of the last 15 minutes) and the highest reading after it."""
        w = self.window(name)
        before = [v for v in self.trace[max(0, w.start - 3):w.start] if v is not None] if w else []
        return (sum(before) / len(before), w.high) if before and w.seen else None
