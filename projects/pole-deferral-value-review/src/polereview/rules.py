"""Numbers of the public overhead line rule, with the page each one comes from."""
from dataclasses import dataclass

BASE = "https://ia.cpuc.ca.gov/gos/go95/"
READ_ON = "2026-12-23"
LINKS = {
    "light": {"name": "Rule 43.2, light loading", "url": BASE + "go_95_rule_43_2.html"},
    "heavy": {"name": "Rule 43.1, heavy loading", "url": BASE + "go_95_rule_43_1.html"},
    "limit": {"name": "Rule 44.3, replacement", "url": BASE + "go_95_rule_44_3.html"},
}


@dataclass(frozen=True)
class Loading:
    name: str
    round_psf: float
    flat_psf: float
    ice_in: float


LIGHT = Loading("light", 8, 13, 0)
HEAVY = Loading("heavy", 6, 10, 0.5)
HEAVY_ABOVE_FT = 3000

NEW_FACTOR = {"A": 4.0, "B": 3.0, "C": 2.0}
REMAINING_SHARE = {"A": 2 / 3, "B": 2 / 3, "C": 1 / 2}

FIBRE_PSI = {"douglas fir": 8000, "southern pine": 8000, "western red cedar": 6000}

TOP_CIRC_IN = {"1": 27, "2": 25, "3": 23, "4": 21, "5": 19, "6": 17, "7": 15}

_FIR = {30: (36.5, 34, 32, 29.5, 27.5, 25.5), 35: (39, 36.5, 34, 31.5, 29, 27), 40: (41, 38.5, 36, 33.5, 31, 28.5),
        45: (43, 40.5, 37.5, 35, 32.5, 30), 50: (45, 42, 39, 36.5, 34), 55: (46.5, 43.5, 40.5, 38), 60: (48, 45, 42, 39)}
_CEDAR = {30: (40, 37.5, 35, 32.5, 30, 28), 35: (42.5, 40, 37.5, 34.5, 32, 30), 40: (45, 42.5, 39.5, 36.5, 34, 31.5),
          45: (47.5, 44.5, 41.5, 38.5, 36, 33), 50: (49.5, 46.5, 43.5, 40, 37.5), 55: (51.5, 48.5, 45, 42),
          60: (53.5, 50, 46.5, 43.5)}


def new_circumference(species: str, length_ft: float, pole_class: str) -> float | None:
    """Typical ground line circumference of a new pole, in inches. None where the class table has no such pole."""
    table = _CEDAR if species == "western red cedar" else _FIR
    column = int(pole_class) - 1
    if not 30 <= length_ft <= 60:
        return None
    below = int(length_ft // 5 * 5)
    above = below if length_ft == below else below + 5
    if column >= len(table[below]) or column >= len(table[above]):
        return None
    a, b = table[below][column], table[above][column]
    return a + (b - a) * (length_ft - below) / 5
