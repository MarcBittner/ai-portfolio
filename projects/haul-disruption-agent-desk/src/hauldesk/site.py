"""The invented mine: what loads, what hauls, which roads there are, and the written procedures."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Shovel:
    id: str
    material: str  # "ore" goes to the crusher, "waste" to the dump
    rate: int  # tonnes an hour it can load
    clay: float  # percent
    largest_truck: int  # payload in tonnes it can reach over
    routes: tuple[tuple[str, int], ...]  # (road, minutes for one full cycle)


@dataclass(frozen=True)
class Truck:
    id: str
    payload: int
    at: str


SHOVELS = {
    s.id: s
    for s in (
        Shovel("S1", "ore", 2600, 16.0, 220, (("Ramp B", 22), ("Ramp C", 30))),
        Shovel("S2", "ore", 2600, 8.0, 220, (("Ramp C", 26),)),
        Shovel("S3", "ore", 2600, 9.0, 220, (("Ramp B", 20), ("Ramp C", 32))),
        Shovel("L4", "waste", 1400, 0.0, 130, (("Dump road", 16),)),
    )
}
TRUCKS = {
    t.id: t
    for t in (
        *(Truck(f"T{n:02d}", 220, "S1") for n in (1, 2, 3)),
        *(Truck(f"T{n:02d}", 220, "S2") for n in (4, 5, 6)),
        *(Truck(f"T{n:02d}", 220, "S3") for n in (7, 8)),
        *(Truck(f"T{n:02d}", 130, "S3") for n in (9, 10)),
        *(Truck(f"T{n:02d}", 130, "L4") for n in (11, 12)),
    )
}
ROADS = ("Ramp B", "Ramp C", "Dump road")
CRUSHER_RATE = 4400
WINDOW = 120  # minutes a plan covers

BLAST = {"at": "14:30", "place": "North bench", "distance_m": {"Ramp B": 420, "Ramp C": 1150, "Dump road": 1900}}

# The people named in the log. A model never sees these names.
CREW = ("Okafor", "Lindqvist", "Marchetti", "Tane", "Dubois")

LOG = (
    ("12:05", "S3 boom cylinder leaking, shovel down. Fitter Lindqvist says not before 17:00."),
    ("12:20", "T04 tagged out, brake temperature alarm. Okafor waiting with it."),
    ("12:50", "Ramp C watered and graded, open again."),
    ("13:10", "T04 back in service after brake test."),
    ("13:25", "Tane reports soft floor at L4, take it easy there."),
)
NOW = "13:40"


@dataclass(frozen=True)
class Section:
    doc: str
    revision: int
    in_force: bool
    title: str
    text: str


PROCEDURES = (
    Section("BL-07", 3, False, "Blast exclusion and road closure",
            "Blast exclusion zone for haul roads and mobile equipment. The exclusion radius is 300 m from the blast. Roads inside the "
            "exclusion radius close 30 minutes before the blast and open 30 minutes after it."),
    Section("BL-07", 4, True, "Blast exclusion",
            "The exclusion radius is 500 m. Roads inside it close 30 minutes before the blast and open 30 minutes after it, "
            "when the shotfirer gives the all clear."),
    Section("CR-02", 5, True, "Crusher feed",
            "Clay in the crusher feed must stay at or below 12 percent. Wet clay above this limit packs the chute and stops the crusher."),
    Section("DI-01", 2, True, "Who may move trucks",
            "The dispatcher may move up to 3 trucks between loading units. Moving more trucks needs the shift supervisor."),
    Section("MO-11", 1, True, "Tagged out equipment",
            "Equipment with a tag stays parked until the fitter removes the tag and writes the release in the shift log."),
    Section("RD-04", 6, True, "Haul road watering",
            "Water haul roads in short passes. Close the road while the surface is slick and open it after a test run."),
    Section("FL-03", 2, True, "Fuel and tyres", "Trucks refuel at crib change. Check tyre pressure when a truck parks for more than an hour."),
)


def minutes(clock: str) -> int:
    hours, mins = clock.split(":")
    return int(hours) * 60 + int(mins)


def clock(at: int) -> str:
    return f"{at // 60 % 24:02d}:{at % 60:02d}"
