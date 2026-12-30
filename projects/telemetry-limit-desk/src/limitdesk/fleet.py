"""A made-up fleet: three units, four channels, ten minutes at 1 Hz, with faults planted on purpose."""

import math
import random

SECONDS = 600
UNITS = ["unit-a", "unit-b", "unit-c"]
CHANNELS = {
    "bus_voltage": ("Bus voltage", "V"),
    "board_temp": ("Board temperature", "°C"),
    "wheel_speed": ("Wheel speed", "rpm"),
    "link_margin": ("Link margin", "dB"),
}
USUAL = {"bus_voltage": (28.2, 0.7), "board_temp": (31, 4), "wheel_speed": (3000, 130), "link_margin": (9, 2)}
FAULTS = [
    {"unit": "unit-b", "start": 200, "name": "Heater stuck on: temperature climbs, then voltage sags"},
    {"unit": "unit-c", "start": 360, "name": "Link lost: the unit stops reporting link margin"},
]


def build(seed: int = 7) -> dict[str, dict[str, list[float | None]]]:
    rng = random.Random(seed)
    data: dict[str, dict[str, list[float | None]]] = {}
    for i, unit in enumerate(UNITS):
        rows: dict[str, list[float | None]] = {c: [] for c in CHANNELS}
        for t in range(SECONDS):
            volt = 28.2 + 0.15 * math.sin(t / 40 + i) + rng.gauss(0, 0.06)
            temp = 31 + 2 * math.sin(t / 90 + i) + rng.gauss(0, 0.25)
            wheel = 3000 + 60 * math.sin(t / 55 + i) + rng.gauss(0, 12)
            link: float | None = 9 + 0.8 * math.sin(t / 30 + i) + rng.gauss(0, 0.2)
            if unit == "unit-b" and t >= 200:
                temp += min((t - 200) * 0.14, 34)
                volt -= min(max(t - 250, 0) * 0.02, 3.4)
            if unit == "unit-c" and t >= 360:
                link = None
            # One-sample glitches: no fault, only bait for a rule that fires at once.
            if (unit, t) in {("unit-a", 130), ("unit-a", 455), ("unit-c", 90)}:
                temp += 24
            if (unit, t) in {("unit-a", 300), ("unit-b", 80)}:
                volt -= 3.2
            rows["bus_voltage"].append(round(volt, 2))
            rows["board_temp"].append(round(temp, 2))
            rows["wheel_speed"].append(round(wheel, 1))
            rows["link_margin"].append(None if link is None else round(link, 2))
        data[unit] = rows
    return data
