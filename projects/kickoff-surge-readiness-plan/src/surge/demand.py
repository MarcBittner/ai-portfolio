from __future__ import annotations

from itertools import pairwise

from .model import Wave

# Minutes from kickoff: the corners of each curve. Everything between corners is a straight line.
CONCURRENT = {
    "games": ((-30, 0), (-10, 1), (150, 1), (165, 0)),  # cameras go on before the game
    "viewers": ((-10, 0), (5, 1), (150, 1), (165, 0)),
}
PER_MINUTE = {
    "tickets": ((-60, 0), (-10, 1), (15, 0)),
    "scans": ((-40, 0), (-5, 1), (20, 0)),
}
RAMP = 15  # minutes in which a wave's viewers press play
FIRST, LAST = -60, 165


def _line(corners, x: float) -> float:
    for (x0, y0), (x1, y1) in pairwise(corners):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return 0.0


def demand(signal: str | None, waves: tuple[Wave, ...], minute: float, turnout: float = 1.0) -> float:
    if signal is None:
        return 0.0
    total = 0.0
    for w in waves:
        x = minute - w.at
        if not FIRST <= x <= LAST:
            continue
        if signal in CONCURRENT:
            # More fans per game do not make more games.
            total += _line(CONCURRENT[signal], x) * (w.games if signal == "games" else w.viewers * turnout)
        elif signal == "starts":
            total += w.viewers / RAMP * turnout if -10 <= x < 5 else 0.0
        else:
            corners = PER_MINUTE[signal]
            peak = 2 / (corners[-1][0] - corners[0][0])
            total += _line(corners, x) * peak * w.tickets * turnout
    return total
