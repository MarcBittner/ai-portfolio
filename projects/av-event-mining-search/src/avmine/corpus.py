"""Synthetic drive-log clips: each has structured attributes (ground truth) and a free-text
description written with one of several paraphrases. Fixed seed, so every number reproduces."""

from __future__ import annotations

import random
from dataclasses import dataclass

ACTORS = {
    "cyclist": ["cyclist", "bicyclist", "person on a bike", "bike rider"],
    "pedestrian": ["pedestrian", "person on foot", "walker", "person crossing"],
    "truck": ["semi truck", "tractor trailer", "heavy lorry", "big rig"],
    "motorcycle": ["motorcycle", "motorbike", "scooter rider"],
    "animal": ["deer", "animal", "stray dog", "wildlife"],
    "worker": ["construction worker", "road crew member", "flagger"],
}
MANEUVERS = {
    "cut_in": ["cuts in front of the ego vehicle", "merges abruptly into our lane", "swerves into the lane ahead"],
    "hard_brake": ["brakes hard ahead", "stops suddenly in the lane", "slams on the brakes"],
    "crossing": ["crosses the road mid-block", "darts across the street", "steps out into traffic"],
    "stopped": ["is stopped in the travel lane", "blocks the lane while parked", "stands still on the roadway"],
    "left_turn": ["makes an unprotected left turn across our path", "turns left in front of the ego vehicle"],
}
WEATHER = {
    "rain": ["heavy rain", "wet road and downpour", "rainstorm"],
    "fog": ["dense fog", "low visibility mist", "thick haze"],
    "snow": ["snowfall", "snow on the road", "blowing snow"],
    "clear": ["clear skies", "dry pavement and sun", "fair weather"],
}
TIME = {
    "night": ["at night", "after dark", "in the middle of the night"],
    "dusk": ["at dusk", "during twilight", "at sunset"],
    "day": ["in daylight", "at midday", "in the afternoon"],
}
ROAD = {
    "highway": ["on a highway", "on the interstate", "on a freeway ramp"],
    "intersection": ["at an urban intersection", "at a city crossing", "at a signalised junction"],
    "work_zone": ["in a work zone", "in a construction area", "near road works"],
    "rural": ["on a rural road", "on a country lane", "on a two-lane road"],
}
FIELDS = {"actor": ACTORS, "maneuver": MANEUVERS, "weather": WEATHER, "time": TIME, "road": ROAD}
N_CLIPS = 1500


@dataclass(frozen=True)
class Clip:
    id: str
    attrs: dict[str, str]
    text: str


def _attrs(rng: random.Random) -> dict[str, str]:
    return {f: rng.choice(list(v)) for f, v in FIELDS.items()}


def build() -> tuple[Clip, ...]:
    rng = random.Random(11)
    out = []
    for i in range(N_CLIPS):
        a = _attrs(rng)
        p = {f: rng.choice(FIELDS[f][a[f]]) for f in FIELDS}
        text = f"{p['actor']} {p['maneuver']} {p['road']} {p['time']}, {p['weather']}"
        a["route"] = f"R{rng.randrange(1, 13):02d}"
        out.append(Clip(f"clip-{i:04d}", a, f"{text}, route {a['route']}"))
    return tuple(out)


QUERIES = (
    ("R07 semi truck hard braking", {"route": "R07", "actor": "truck", "maneuver": "hard_brake"}),
    ("route R03 person on a bike cutting in", {"route": "R03", "actor": "cyclist", "maneuver": "cut_in"}),
    ("R11 deer", {"route": "R11", "actor": "animal"}),
    ("cyclist cut-in after dark", {"actor": "cyclist", "maneuver": "cut_in", "time": "night"}),
    ("pedestrian jaywalking in fog on a country lane", {"actor": "pedestrian", "maneuver": "crossing", "weather": "fog", "road": "rural"}),
    ("big truck stopped in lane at a work zone", {"actor": "truck", "maneuver": "stopped", "road": "work_zone"}),
    ("deer on a country road after dark", {"actor": "animal", "road": "rural", "time": "night"}),
    ("motorbike merging abruptly on the interstate", {"actor": "motorcycle", "maneuver": "cut_in", "road": "highway"}),
    ("flagger stepping into traffic near road works", {"actor": "worker", "maneuver": "crossing", "road": "work_zone"}),
    ("sudden stop by a person on a bike at sunset", {"actor": "cyclist", "maneuver": "hard_brake", "time": "dusk"}),
    ("unprotected left across our path in snow", {"maneuver": "left_turn", "weather": "snow"}),
    ("walker crossing at a city junction at midday", {"actor": "pedestrian", "road": "intersection", "time": "day"}),
    ("wildlife in mist", {"actor": "animal", "weather": "fog"}),
    ("lorry slams on brakes on a freeway", {"actor": "truck", "maneuver": "hard_brake", "road": "highway"}),
    ("scooter rider turning left in front of us at twilight", {"actor": "motorcycle", "maneuver": "left_turn", "time": "dusk"}),
)


def gold(attrs: dict[str, str], clips: tuple[Clip, ...]) -> set[str]:
    return {c.id for c in clips if all(c.attrs[k] == v for k, v in attrs.items())}
