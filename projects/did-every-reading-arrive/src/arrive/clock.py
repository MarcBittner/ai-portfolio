"""The made-up shift: every truck takes one numbered reading each STEP seconds from 06:00."""

START = 6 * 3600
STEP = 10
TRUCKS = range(1, 9)
CUT_TRUCK = 7


def time_of(seq: int) -> str:
    s = START + (seq - 1) * STEP
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"
