"""Invented companies and a deterministic monthly price history. Nothing here is real."""

import random
from dataclasses import dataclass

MONTHS = 60
START = (2021, 1)


@dataclass(frozen=True)
class Company:
    sym: str
    name: str
    theme: str
    mcap_b: float
    does: str


def _c(sym: str, name: str, theme: str, mcap_b: float, does: str) -> Company:
    return Company(sym, name, theme, mcap_b, does)


UNIVERSE: list[Company] = [
    _c("GRDL", "Gridline Transformers", "grid", 42.0, "transformers and substations"),
    _c("VLTA", "Voltarc Transmission", "grid", 18.5, "high-voltage power lines"),
    _c("BTRY", "Stackcell Storage", "grid", 3.2, "grid battery storage"),
    _c("ATMC", "Atomic Harbor", "nuclear", 27.0, "small modular reactors"),
    _c("URNM", "Redrock Uranium", "nuclear", 6.4, "uranium mining"),
    _c("FSNB", "Fission Bay Services", "nuclear", 2.1, "reactor maintenance"),
    _c("WAFR", "Waferfield", "chips", 210.0, "chip fabrication"),
    _c("LTHO", "Lithon Tools", "chips", 95.0, "lithography equipment"),
    _c("PKGX", "Packet Silicon", "chips", 12.0, "AI accelerator chips"),
    _c("CHLL", "Chillworks Thermal", "cooling", 14.0, "data-center liquid cooling"),
    _c("AQFR", "Aquifer Systems", "cooling", 4.6, "water treatment and supply"),
    _c("PUMP", "Northpump", "cooling", 8.8, "industrial pumps"),
    _c("AEGS", "Aegis Ridge", "defense", 88.0, "air defense systems"),
    _c("DRNE", "Kestrel Drones", "defense", 3.9, "military drones"),
    _c("ORBT", "Orbital Watch", "defense", 11.0, "surveillance satellites"),
    _c("LNGV", "Longview Bio", "aging", 31.0, "age-related disease drugs"),
    _c("CARE", "Hearthside Care", "aging", 5.5, "senior living and home care"),
    _c("JNTX", "Jointworks Medical", "aging", 16.0, "joint replacement implants"),
    _c("ARMX", "Armature Robotics", "robotics", 24.0, "factory robot arms"),
    _c("PICK", "Picklane Automation", "robotics", 7.2, "warehouse automation"),
    _c("SNSR", "Senseform", "robotics", 2.6, "machine vision sensors"),
    _c("LOCK", "Lockstep Security", "cyber", 54.0, "identity and access security"),
    _c("PRMT", "Perimeter Labs", "cyber", 9.1, "network threat detection"),
    _c("CRYP", "Cipherhold", "cyber", 4.3, "encryption and key management"),
    _c("PTRO", "Petrolane", "oil", 120.0, "oil drilling and refining"),
    _c("SHLE", "Shalefront", "oil", 7.7, "shale oil production"),
    _c("LEAF", "Goldleaf Tobacco", "tobacco", 40.0, "cigarettes"),
]

BY_SYM = {c.sym: c for c in UNIVERSE}
THEMES = sorted({c.theme for c in UNIVERSE})

_THEME_DRIFT = {
    "grid": 0.006, "nuclear": 0.007, "chips": 0.008, "cooling": 0.005, "defense": 0.004,
    "aging": 0.001, "robotics": 0.003, "cyber": 0.004, "oil": 0.000, "tobacco": -0.001,
}
_THEME_VOL = {
    "grid": 0.05, "nuclear": 0.08, "chips": 0.09, "cooling": 0.06, "defense": 0.045,
    "aging": 0.05, "robotics": 0.07, "cyber": 0.065, "oil": 0.07, "tobacco": 0.035,
}


def month_label(i: int) -> str:
    y, m = divmod(START[1] - 1 + i, 12)
    return f"{START[0] + y}-{m + 1:02d}"


def _seed(text: str) -> int:
    return sum((i + 1) * ord(ch) for i, ch in enumerate(text))


def _history() -> dict[str, list[float]]:
    market = random.Random(7)
    mkt = [market.gauss(0.003, 0.04) for _ in range(MONTHS)]
    theme_shock = {}
    for t in _THEME_DRIFT:
        r = random.Random(_seed(t))
        theme_shock[t] = [r.gauss(0.0, _THEME_VOL[t] * 0.6) for _ in range(MONTHS)]
    out: dict[str, list[float]] = {}
    for c in UNIVERSE:
        r = random.Random(_seed(c.sym))
        beta = 0.7 + r.random() * 0.6
        small = 0.002 if c.mcap_b < 10 else 0.0
        price = 100.0
        series = [price]
        for i in range(1, MONTHS):
            ret = (_THEME_DRIFT[c.theme] + small + beta * mkt[i] + theme_shock[c.theme][i]
                   + r.gauss(0.0, _THEME_VOL[c.theme] * 0.7))
            price = max(1.0, price * (1.0 + max(-0.6, ret)))
            series.append(round(price, 4))
        out[c.sym] = series
    return out


PRICES = _history()


def mcap_at(sym: str, month: int) -> float:
    """Market cap at a month, scaled from the latest figure by price, so it is point-in-time."""
    p = PRICES[sym]
    return BY_SYM[sym].mcap_b * p[month] / p[-1]


def trailing_return(sym: str, month: int, window: int = 12) -> float | None:
    if month < window:
        return None
    p = PRICES[sym]
    return p[month] / p[month - window] - 1.0
