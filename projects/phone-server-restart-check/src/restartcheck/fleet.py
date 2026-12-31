"""The made-up fleet, its made-up week of calls, and the one real figure: the price of a cloud server."""

from typing import NamedTuple


class Place(NamedTuple):
    name: str
    short: str
    servers: int
    share: float
    data_center: bool


PLACES = (
    Place("East data center", "east", 8, 0.35, True),
    Place("Central data center", "central", 6, 0.27, True),
    Place("West data center", "west", 6, 0.23, True),
    Place("Cloud region", "cloud", 4, 0.15, False),
)
LINES_PER_SERVER = 240  # calls one server carries at the same time
RESTART_MINUTES = 10
TARGET = 0.001  # at most 1 new call in 1,000 finds no free line
RENT_LIMIT = 12  # servers the cloud account lets you add

PRICE_PER_HOUR = 0.338  # US dollars, Azure F8s v2, Linux, pay as you go, East US
PRICE_NAME = "Azure F8s v2, Linux, pay as you go, East US"
PRICE_URL = (
    "https://prices.azure.com/api/retail/prices?$filter=armRegionName%20eq%20%27eastus%27%20and%20armSkuName%20eq%20"
    "%27Standard_F8s_v2%27%20and%20priceType%20eq%20%27Consumption%27"
)
PRICE_READ = "2026-12-31"

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
PEAK_CALLS = 72_000  # calls in the busiest hour of an ordinary weekday
_DAY_FACTOR = (1.05, 1.0, 0.98, 0.97, 0.92, 0.45, 0.38)
_SHAPE = (0.14, 0.11, 0.10, 0.10, 0.11, 0.15, 0.25, 0.45, 0.72, 0.92, 1.00, 0.97,
          0.85, 0.90, 0.98, 0.94, 0.86, 0.72, 0.62, 0.58, 0.50, 0.40, 0.28, 0.19)
CALLS = tuple(round(PEAK_CALLS * d * s, -2) for d in _DAY_FACTOR for s in _SHAPE)  # per hour, Monday 00:00 on

FIRST_START = 3 * 24 + 18  # "tonight" is Thursday; the first start offered is 18:00
STARTS = 24


def call_minutes(hour: int) -> float:
    """Average length of a call: short in office hours, longer in the evening."""
    h = hour % 24
    if 8 <= h < 17:
        return 3.0
    if 17 <= h < 23:
        return 6.0
    return 4.0


def label(minute: int) -> str:
    day, rest = divmod(minute, 24 * 60)
    return f"{DAYS[day % 7]} {rest // 60:02d}:{rest % 60:02d}"
