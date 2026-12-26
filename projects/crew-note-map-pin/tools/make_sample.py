"""Draws the invented valley: src/notepin/data/network.json and web/public/imagery.webp.

Run from the project folder with numpy and pillow installed: python tools/make_sample.py
Positions are written in metres here. They are turned into longitude and latitude on the way out.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, "src")
from notepin.geo import OnLine, Plane

PLANE = Plane(-99.62, 44.02)
MID = np.array([3000.0, 2000.0])
LINES = {
    ("Alder River", "water"): [(0, 2350), (900, 2450), (1530, 2235), (2100, 2050), (2700, 1900), (3600, 2090), (4500, 1950),
                               (5300, 1620), (6000, 1500)],
    ("Quarry Creek", "water"): [(2560, 4000), (2480, 3400), (2330, 2850), (2300, 2300), (2280, 2005)],
    ("Heron Ditch", "water"): [(4330, 0), (4230, 600), (4080, 1200), (4030, 1700), (4020, 2025)],
    ("Mill Road", "road"): [(1500, 0), (1500, 900), (1550, 1700), (1530, 2235), (1480, 3300), (1450, 4000)],
    ("Ferry Road", "road"): [(3560, 0), (3650, 1000), (3600, 2090), (3700, 3000), (3780, 4000)],
    ("Levee Road", "road"): [(0, 2560), (900, 2660), (1520, 2440), (2130, 2235), (2700, 2085), (3600, 2275), (4550, 2130),
                             (5350, 1800), (6000, 1680)],
    ("South Bank Road", "road"): [(0, 2130), (870, 2230), (1540, 2020), (2050, 1840), (2690, 1690), (3610, 1880),
                                  (4440, 1750), (5230, 1430), (6000, 1300)],
    ("County Road 9", "road"): [(0, 700), (1500, 760), (3630, 830), (6000, 900)],
    ("Quarry Road", "road"): [(0, 3450), (1475, 3400), (3730, 3380), (6000, 3300)],
}
CULVERTS = {  # number: (road, metre reading, "x" along an east-west road or "y" along a north-south one)
    11: ("Levee Road", 480), 12: ("Levee Road", 1090), 13: ("Levee Road", 1800), 14: ("Levee Road", 2303),
    15: ("Levee Road", 3110), 16: ("Levee Road", 3168), 17: ("Levee Road", 4210), 18: ("Levee Road", 5080),
    21: ("South Bank Road", 560), 22: ("South Bank Road", 1130), 23: ("South Bank Road", 1790),
    24: ("South Bank Road", 2420), 25: ("South Bank Road", 3150), 26: ("South Bank Road", 4035),
    27: ("South Bank Road", 4820),
    31: ("Mill Road", 420), 32: ("Mill Road", 1310), 33: ("Mill Road", 2730), 34: ("Mill Road", 3010),
    41: ("Ferry Road", 480), 42: ("Ferry Road", 1360), 43: ("Ferry Road", 2590), 44: ("Ferry Road", 3050),
    51: ("County Road 9", 760), 52: ("County Road 9", 2550), 53: ("County Road 9", 4183), 54: ("County Road 9", 5200),
    61: ("Quarry Road", 700), 62: ("Quarry Road", 2477), 63: ("Quarry Road", 4600),
}
OTHERS = [
    ("B-1", "bridge", "Mill Road bridge", (1530, 2235)), ("B-2", "bridge", "Ferry Road bridge", (3600, 2090)),
    ("P-1", "pump station", "Pump station 1", (1200, 2430)), ("P-2", "pump station", "Pump station 2", (2560, 1840)),
    ("P-3", "pump station", "Pump station 3", (4000, 2130)), ("P-4", "pump station", "Pump station 4", (5150, 1580)),
    ("G-1", "gate", "Gate 1", (2240, 2110)), ("G-2", "gate", "Gate 2", (2200, 1945)),
    ("G-3", "gate", "Gate 3", (4070, 1960)), ("G-4", "gate", "Gate 4", (4700, 1930)),
]


# text, the asset that was meant, the phone: metres east, metres north, accuracy, seconds before the note
INBOX = [
    ("Culvert is washed out, left bank, about three hundred yards downstream of the Mill Road bridge.",
     "C-13", (1790, 1925, 12, 25)),
    ("Pump station 3 has no power, left bank just below the Ferry Road bridge.", "P-3", (3975, 2170, 8, 15)),
    ("Pipe is plugged with debris on Levee Road, about five hundred yards upstream of the Ferry Road bridge.", "C-16", None),
    ("C twenty-one is cracked, Levee Road, five hundred yards upstream of the Mill Road bridge.",
     "C-12", (1120, 2600, 15, 30)),
    ("Culvert is gone by the creek, I can't get any closer. Need a crew here.", "C-62", None),
    ("Second culvert north of the Mill Road bridge, water is over the road.", "C-34", (1500, 2950, 20, 150)),
]
TRIAL = [
    ("Culvert blocked on South Bank Road, about 250 yards below the Mill Road bridge.", "C-23", (3630, 1780, 10, 10)),
    ("Water over the road at culvert 32, Mill Road.", "C-32", (1520, 1290, 9, 20)),
    ("Gate 3 is jammed, right bank, five hundred yards downstream of the Ferry Road bridge.", "G-3", (4060, 1900, 14, 5)),
    ("First culvert south of the Ferry Road bridge is washed out.", "C-42", (3630, 1400, 18, 40)),
    ("Pipe under Levee Road is plugged, 300 yards from the Mill Road bridge, downstream side.", "C-13", (1840, 2330, 25, 30)),
    ("Culvert on County Road 9 by the ditch has scour around the headwall.", "C-53", None),
    ("Pump station 2 won't start, right bank.", "P-2", (2580, 1800, 12, 50)),
    ("Washed out pipe on Quarry Road, half a mile east of Mill Road.", "C-62", (1490, 3060, 30, 25)),
    ("Third culvert... no wait, second culvert north of the Mill Road bridge is blocked.", "C-34", (1490, 3040, 11, 15)),
    ("C forty-three is running clear, Ferry Road, north of the river.", "C-43", (3650, 2600, 9, 12)),
    ("Culvert washed out about 600 yards north of the Ferry Road bridge.", "C-43", (3705, 3020, 40, 45)),
    ("Levee Road culvert, two hundred yards west of here, water's over the road.", "C-17", (4400, 2140, 10, 8)),
    ("Debris on the Mill Road bridge, south bank side is worst.", "B-1", (1545, 2150, 10, 10)),
    ("Gate 2 is stuck open, right bank, by Quarry Creek.", "G-2", (2190, 1900, 16, 35)),
    ("Culvert on the south side of the river, quarter mile downstream of the Ferry Road bridge, it's cracked.", "C-26",
     (4000, 1860, 12, 20)),
    ("Blocked pipe on Levee Road about 700 yards downstream of the Ferry Road bridge.", "C-17", (3640, 2300, 15, 30)),
    ("C eighteen is washed out on Levee Road.", "C-18", (5050, 1920, 10, 5)),
    ("Culvert's flooded, left bank, I'm across from it on South Bank Road, 350 yards below the Mill Road bridge.", "C-13",
     (1800, 1930, 8, 10)),
    ("The pipe on Levee Road about a quarter mile upstream of the Ferry Road bridge is choked.", "C-16", (3190, 2210, 10, 15)),
    ("Culvert blocked on Levee Road, 550 yards upstream of the Ferry Road bridge.", "C-15", (3100, 2200, 45, 40)),
    ("Water across the road at the culvert on Ferry Road, a mile south of the river.", "C-41", (3630, 1340, 20, 30)),
    ("C thirteen is cracked, County Road 9.", "C-53", (4170, 870, 12, 18)),
    ("Gate 4 is leaking, left bank.", "G-4", (4720, 1990, 22, 20)),
    ("Pump station four has lost power, right bank.", "P-4", (5120, 1500, 14, 200)),
    ("Culvert washed out on Mill Road, 400 yards south of County Road 9.", "C-31", (1535, 1280, 16, 25)),
    ("Pipe's blocked on Mill Road.", "C-32", (1530, 1330, 12, 15)),
    ("Culvert on Levee Road, 200 yards east of the Mill Road bridge, is washed out.", "C-13", None),
    ("Sinkhole over the culvert at the west end of Quarry Road.", "C-61", (740, 3400, 25, 20)),
    ("Culvert blocked, right bank, about half a mile above the Ferry Road bridge.", "C-25", (3120, 1720, 20, 30)),
    ("Next culvert upstream of pump station 1 on Levee Road is plugged.", "C-12", (1150, 2580, 14, 12)),
    ("Culvert on Levee Road above the Mill Road bridge, about 600 yards, is damaged.", "C-12", None),
    ("Culvert gone on South Bank Road, a thousand yards downstream of the Mill Road bridge.", "C-24", (1830, 1900, 18, 22)),
    ("C-26 not blocked any more, running fine, South Bank Road.", "C-26", (4050, 1850, 10, 14)),
    ("Water's over Ferry Road at the second culvert north of the river.", "C-44", (3720, 3090, 17, 28)),
    ("Pipe washed out on Levee Road, 400 yards upstream of the Mill Road bridge, sorry, downstream.", "C-13",
     (1860, 2340, 15, 20)),
    ("Culvert on South Bank Road is blocked, 200 yards west of Mill Road.", "C-22", (1200, 2160, 22, 60)),
    # In these two the crew says left for right. The phone is where it should be.
    ("Culvert washed out, left bank, about 300 yards downstream of the Mill Road bridge.", "C-23", (1780, 1960, 9, 15)),
    ("Pipe is blocked, left bank, 500 yards upstream of the Mill Road bridge.", "C-22", (1140, 2140, 13, 20)),
    # Here the crew guesses the distance 18% and 24% short, and the neighbour 59 m away fits better.
    ("Pipe's cracked on Levee Road, about 380 metres upstream of the Ferry Road bridge.", "C-15", None),
    ("Culvert is choked on Levee Road, maybe 350 metres above the Ferry Road bridge.", "C-15", None),
]


def notes(rows) -> list:
    out_ = []
    for n, (text, meant, phone) in enumerate(rows, 1):
        lon, lat = out([phone[:2]])[0] if phone else (None, None)
        out_.append({"id": n, "text": text, "meant": meant,
                     "fix": {"lon": lon, "lat": lat, "accuracy": phone[2], "age": phone[3]} if phone else None})
    return out_


def on_road(road: str, at: float) -> tuple[float, float]:
    line = np.array(LINES[(road, "road")], float)
    axis = 1 if road in ("Mill Road", "Ferry Road") else 0
    other = np.interp(at, line[:, axis], line[:, 1 - axis])
    return (float(other), at) if axis else (at, float(other))


def out(xy) -> list:
    return [[round(v, 6) for v in p] for p in PLANE.to_lonlat(np.array(xy, float) - MID).tolist()]


def network() -> dict:
    features = [{"type": "Feature", "properties": {"kind": kind, "name": name},
                 "geometry": {"type": "LineString", "coordinates": out(xy)}} for (name, kind), xy in LINES.items()]
    assets = OTHERS + [(f"C-{n}", "culvert", f"Culvert C-{n}", on_road(*at)) for n, at in CULVERTS.items()]
    features += [{"type": "Feature", "properties": {"id": i, "kind": kind, "name": name},
                  "geometry": {"type": "Point", "coordinates": out([xy])[0]}} for i, kind, name, xy in assets]
    return {"type": "FeatureCollection", "features": features}


def smooth(rng, shape, size) -> np.ndarray:
    small = rng.random((shape[0] // size + 3, shape[1] // size + 3)).astype(np.float32)
    big = Image.fromarray(small).resize((shape[1] + 2 * size, shape[0] + 2 * size), Image.Resampling.BICUBIC)
    return np.asarray(big)[size : size + shape[0], size : size + shape[1]]


def imagery(cell: float = 4.0) -> Image.Image:
    """An invented picture from the air after the storm: fields, brown water beyond the banks, roads and tree lines."""
    rng = np.random.default_rng(7)
    pad = 400
    w, h = int((6000 + 2 * pad) / cell), int((4000 + 2 * pad) / cell)
    x = -pad + (np.arange(w) + 0.5) * cell
    y = 4000 + pad - (np.arange(h) + 0.5) * cell
    pts = np.column_stack((np.tile(x, h), np.repeat(y, w)))
    far = {}
    for (name, _), xy in LINES.items():
        a = np.array(xy, float)
        a[0] += (a[0] - a[1]) / np.hypot(*(a[0] - a[1])) * 900
        if name not in ("Quarry Creek", "Heron Ditch"):  # these two end in the river
            a[-1] += (a[-1] - a[-2]) / np.hypot(*(a[-1] - a[-2])) * 900
        far[name] = OnLine(pts, a).distance.reshape(h, w)
    noise, fine = smooth(rng, (h, w), 90), smooth(rng, (h, w), 9)
    # Fields are blocks in a slightly turned grid, each with one crop colour.
    u = (pts[:, 0] * 0.985 + pts[:, 1] * 0.17).reshape(h, w)
    v = (pts[:, 1] * 0.985 - pts[:, 0] * 0.17).reshape(h, w)
    iu, iv = np.floor(u / 430).astype(int) % 64, np.floor(v / 290).astype(int) % 64
    crops = np.array([(92, 106, 66), (112, 116, 74), (128, 120, 84), (82, 98, 62), (104, 112, 78), (138, 130, 96)], float)
    img = crops[rng.integers(0, len(crops), (64, 64))[iv, iu]]
    furrow = 3.0 * np.sin(np.where((iu + iv) % 2, u, v) / 11.0)
    img += (furrow + 26 * (noise - 0.5) + 16 * (fine - 0.5) + rng.normal(0, 3, (h, w)))[..., None]
    edge = np.minimum(np.minimum(u % 430, 430 - u % 430), np.minimum(v % 290, 290 - v % 290))
    img[(edge < 7) & (fine > 0.42)] = (58, 72, 46)
    river = far["Alder River"]
    creek = np.minimum(far["Quarry Creek"], far["Heron Ditch"])
    trees = ((river < 120 + 60 * noise) | (creek < 34 + 20 * noise)) & (fine > 0.5)
    img[trees] = np.array((50, 68, 42)) + 30 * (fine[trees][:, None] - 0.5)
    spill = (river < 34 + 95 * np.clip(noise - 0.42, 0, 1) * 2.2) | (creek < 8 + 34 * np.clip(noise - 0.5, 0, 1) * 2)
    water = np.array((118, 104, 78)) + 14 * (fine - 0.5)[..., None]
    img[spill] = water[spill]
    img[river < 30] = (np.array((104, 92, 70)) + 10 * (fine - 0.5)[..., None])[river < 30]
    for (name, kind) in LINES:
        if kind == "road":
            img[far[name] < 8] = (186, 180, 166)
    picture = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    west, south = out([(-pad, -pad)])[0]
    east, north = out([(6000 + pad, 4000 + pad)])[0]
    print("imagery bounds", [[south, west], [north, east]])
    return picture


if __name__ == "__main__":
    Path("src/notepin/data/network.json").write_text(json.dumps(network(), indent=1) + "\n")
    for name, rows in (("sample_notes", INBOX), ("trial_notes", TRIAL)):
        Path(f"src/notepin/data/{name}.json").write_text(json.dumps(notes(rows), indent=1) + "\n")
    imagery().save("web/public/imagery.webp", quality=62, method=6)
