"""Synthetic drive-log clips: each has structured attributes (ground truth) and a free-text
description written with one of several paraphrases. Fixed seed, so every number reproduces. Each drive holds CLIPS_PER_DRIVE clips that share
weather, time and road, so a split by clip leaks a drive into both sides."""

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
N_DRIVES = 120
CLIPS_PER_DRIVE = 12
N_BATCHES = 12
BAD_BATCH = "batch-07"
SWAP = {"cyclist": "pedestrian", "pedestrian": "cyclist"}


@dataclass(frozen=True)
class Clip:
    id: str
    drive: str
    batch: str
    attrs: dict[str, str]
    label: str
    text: str


def build() -> tuple[Clip, ...]:
    rng = random.Random(11)
    out = []
    for d in range(N_DRIVES):
        scene = {f: rng.choice(list(FIELDS[f])) for f in ("weather", "time", "road")}
        batch = f"batch-{d % N_BATCHES + 1:02d}"
        for _ in range(CLIPS_PER_DRIVE):
            a = {f: rng.choice(list(FIELDS[f])) for f in ("actor", "maneuver")} | scene
            p = {f: rng.choice(FIELDS[f][a[f]]) for f in FIELDS}
            text = f"{p['actor']} {p['maneuver']} {p['road']} {p['time']}, {p['weather']}"
            label = SWAP.get(a["actor"], a["actor"]) if batch == BAD_BATCH else a["actor"]
            out.append(Clip(f"clip-{len(out):04d}", f"drive-{d:03d}", batch, a, label, text))
    return tuple(out)
