"""Write the invented office files and the answers they are tested against: python tools/make_samples.py DOWNLOADS

Runs apart from the app on purpose: positions, projections, NAD27 shifts and zone distances here come from
PROJ (pyproj) and shapely, so web/src/*.test.ts compares the app with a second implementation.
DOWNLOADS also holds us_noaa_conus.tif from cdn.proj.org.
"""

import json
import random
import sys
from pathlib import Path

import pyproj
from shapely import set_precision
from shapely.geometry import Point, Polygon

pyproj.datadir.append_data_dir(sys.argv[1])
from pyproj import CRS, Transformer  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
study = json.loads((ROOT / "web/public/data/study.json").read_text())
rng = random.Random(41)
UTM = Transformer.from_crs(4269, 26910, always_xy=True)
zone = set_precision(Polygon([UTM.transform(*p) for p in study["zone"]["coordinates"][0]]), 0)
edge = zone.exterior


def to_27(lon, lat, target=4267):
    shift = Transformer.from_pipeline(
        "+proj=pipeline +step +proj=unitconvert +xy_in=deg +xy_out=rad "
        "+step +inv +proj=hgridshift +grids=us_noaa_conus.tif +step +proj=unitconvert +xy_in=rad +xy_out=deg"
    )
    lon, lat = shift.transform(lon, lat)
    if target == 4267:
        return lon, lat
    crs = CRS(target)
    return Transformer.from_crs(crs.geodetic_crs, crs, always_xy=True).transform(lon, lat)


def distance(lon, lat):
    p = Point(UTM.transform(lon, lat))
    return edge.distance(p) * (-1 if zone.contains(p) else 1)


vertices = [c for road in study["local"] for c in road]
rng.shuffle(vertices)
used = []


def place(low, high, side=None):
    """An unused spot by a road whose distance to the zone edge is in [low, high] m; side is east or west."""
    for lon, lat in vertices:
        d = distance(lon, lat)
        if not low <= d <= high:
            continue
        x, y = UTM.transform(lon, lat)
        near = edge.interpolate(edge.project(Point(x, y)))
        bearing_east = (near.x - x) * (1 if d < 0 else -1) / max(abs(d), 1)
        if side == "east" and bearing_east < 0.85 or side == "west" and bearing_east > -0.85:
            continue
        if any((x - a) ** 2 + (y - b) ** 2 < 900**2 for a, b in used):
            continue
        used.append((x, y))
        return [round(lon, 7), round(lat, 7)]
    raise SystemExit(f"no spot for {low} {high} {side}")


def noisy(p, metres):
    x, y = UTM.transform(*p)
    a = rng.uniform(-1, 1) * metres
    b = rng.uniform(-1, 1) * metres
    return UTM.transform(x + a, y + b, direction="INVERSE")


def thrown(p, low, high, angle):
    """A geocoder that fell back to a street or ZIP centre."""
    import math

    x, y = UTM.transform(*p)
    r = rng.uniform(low, high)
    return UTM.transform(x + r * math.cos(angle), y + r * math.sin(angle), direction="INVERSE")


INSIDE, OUTSIDE = (-900, -150), (150, 2500)
SITES = {
    "CH-01": ("Quail Hollow Care Home", 64, INSIDE),
    "CH-02": ("Millrace Senior Living", 88, INSIDE),
    "CH-03": ("Larkspur House", 22, OUTSIDE),
    "CH-04": ("Two Oaks Residence", 41, INSIDE),
    "CH-05": ("Granite Lane Care Home", 57, OUTSIDE),
    "CH-06": ("Fern Terrace", 36, INSIDE),
    "CH-07": ("Sundial Assisted Living", 73, OUTSIDE),
    "CH-08": ("Old Ferry Care Home", 49, INSIDE),
    "CH-09": ("Blue Heron Residence", 30, INSIDE),
    "CL-01": ("Westbank Dialysis", 38, INSIDE),
    "CL-02": ("Canal Street Clinic", 25, OUTSIDE),
    "CL-03": ("Eastfield Dialysis", 44, (-62, -38, "east")),
    "CL-04": ("Orchard Road Clinic", 18, (-70, -40, "east")),
    "CL-05": ("Hilltop Infusion Center", 27, (35, 65, "west")),
    "CL-06": ("Stonebridge Clinic", 21, OUTSIDE),
    "CL-07": ("Juniper Family Clinic", 16, INSIDE),
    "CL-08": ("Prairie Star Clinic", 19, OUTSIDE),
    "CL-09": ("Riverbend Urgent Care", 32, INSIDE),
    "CL-10": ("Copperline Clinic", 14, OUTSIDE),
    "SH-01": ("Fairground Shelter", 220, OUTSIDE),
    "SH-02": ("Grange Hall Shelter", 90, (-330, -200)),
    "SH-03": ("Lincoln Gym Shelter", 160, (150, 330)),
    "SH-04": ("Depot Shelter", 75, INSIDE),
    "SH-05": ("Harvest Church Shelter", 110, OUTSIDE),
    "SH-06": ("Tannery Shelter", 60, (-330, -200)),
    "SH-07": ("Union Hall Shelter", 130, OUTSIDE),
    "SH-08": ("Mesa School Shelter", 185, OUTSIDE),
    "WS-01": ("Well 3 pump house", 0, INSIDE),
    "WS-02": ("North intake", 0, INSIDE),
    "WS-03": ("Chlorine building", 4, (30, 55, "east")),
    "WS-04": ("Booster station A", 0, OUTSIDE),
    "WS-05": ("Booster station B", 0, OUTSIDE),
    "WS-06": ("South treatment plant", 11, INSIDE),
    "WS-07": ("Ridge tank", 0, OUTSIDE),
    "HO-01": ("Mercy Bend Hospital", 210, OUTSIDE),
    "HO-02": ("Valley Oak Hospital", 145, INSIDE),
    "HO-03": ("Red Barn Rehabilitation", 80, OUTSIDE),
}
truth = {}
for key in sorted(SITES, key=lambda k: len(SITES[k][2]) == 2):
    truth[key] = place(*SITES[key][2])
KNOWN = "CH-02 CH-05 CH-08 CL-01 CL-02 CL-07 CL-08 SH-01 SH-02 SH-05 SH-07 HO-01 HO-02 HO-03".split()
known = [{"id": k, "name": SITES[k][0], "people": SITES[k][1], "lon": truth[k][0], "lat": truth[k][1]} for k in KNOWN]


def of(prefix):
    return [k for k in sorted(SITES) if k.startswith(prefix)]


# 1. Care homes: Esri JSON that says WGS 84 but holds State Plane feet. One record has two digits swapped.
plane = Transformer.from_crs(4269, 2225, always_xy=True)
features = []
for k in of("CH"):
    x, y = plane.transform(*noisy(truth[k], 5))
    if k == "CH-06":
        s = f"{y:.1f}"
        y = float(s[0] + s[2] + s[1] + s[3:])
    features.append(
        {
            "attributes": {"FACILITY_ID": k, "NAME": SITES[k][0], "PEOPLE": SITES[k][1]},
            "geometry": {"x": round(x, 1), "y": round(y, 1)},
        }
    )
care = json.dumps(
    {"geometryType": "esriGeometryPoint", "spatialReference": {"wkid": 4326}, "features": features}, indent=1
)


def table(rows, header):
    return "\n".join([header, *(",".join(map(str, r)) for r in rows)]) + "\n"


# 2. Clinics: a CSV with no datum named. The positions are NAD27.
clinics = table(
    [
        (k, SITES[k][0], SITES[k][1], f"{q[1]:.6f}", f"{q[0]:.6f}")
        for k in of("CL")
        for q in [to_27(*noisy(truth[k], 5))]
    ],
    "id,name,people,latitude,longitude",
)
# 3. Shelters: geocoded by hand, off by hundreds of metres in all directions; and the file sent the second time.
for turn in range(60):
    bad = {k: thrown(truth[k], 260, 780, turn / 10 + i * 2.4) for i, k in enumerate(of("SH"))}
    if sum((distance(*bad[k]) < 0) != (distance(*truth[k]) < 0) for k in bad) >= 3:
        break
shelters_bad = table(
    [(k, SITES[k][0], SITES[k][1], f"{bad[k][0]:.5f}", f"{bad[k][1]:.5f}") for k in of("SH")],
    "id,name,people,longitude,latitude",
)
shelters_ok = table(
    [(k, SITES[k][0], SITES[k][1], f"{q[0]:.6f}", f"{q[1]:.6f}") for k in of("SH") for q in [noisy(truth[k], 5)]],
    "id,name,people,longitude,latitude",
)
# 4. Water sites: the minus sign of the longitude is missing, no datum, and no site that is already on the map.
water = table(
    [(k, SITES[k][0], SITES[k][1], f"{-truth[k][0]:.6f}", f"{truth[k][1]:.6f}") for k in of("WS")],
    "id,name,people,longitude,latitude",
)
(ROOT / "web/src/data/samples.json").write_text(
    json.dumps(
        {
            "known": known,
            "care": care,
            "clinics": clinics,
            "shelters": shelters_bad,
            "sheltersResent": shelters_ok,
            "water": water,
        },
        indent=1,
    )
)

# Answers for the tests.
grid = [(-122.3, 40.4), (-124.1, 40.8), (-95.3, 29.7), (-73.9, 40.7), (-87.6, 41.9), (-105.2, 39.7), (-80.6, 28.4)]
codes = [int(c) for c in json.loads((ROOT / "web/src/data/systems.json").read_text())["systems"]] + [3857]
answers = {
    "shift": [{"nad83": p, "nad27": list(to_27(*p))} for p in grid],
    "projected": [],
    "sites": {
        k: {
            "lon": v[0],
            "lat": v[1],
            "metres": round(distance(*v), 2),
            "asNad27": round(
                distance(
                    *Transformer.from_pipeline(
                        "+proj=pipeline +step +proj=unitconvert +xy_in=deg +xy_out=rad +step +proj=hgridshift "
                        "+grids=us_noaa_conus.tif +step +proj=unitconvert +xy_in=rad +xy_out=deg"
                    ).transform(*v)
                ),
                2,
            ),
            "nad27AsRead": round(distance(*to_27(*v)), 2),
        }
        for k, v in truth.items()
    },
    "sheltersAsSent": {k: round(distance(*v), 2) for k, v in bad.items()},
}
for code in codes:
    crs = CRS(code)
    a = crs.area_of_use
    lon, lat = round((max(a.west, -124.5) + a.east) / 2, 2), round((a.south + a.north) / 2, 2)
    if code == 3857 or "UTM" in crs.name:
        lon, lat = (-122.3 if code == 3857 else 6 * int(crs.name.split()[-1][:-1]) - 182.5), 40.4
    base = crs.geodetic_crs.to_epsg()
    if base == 4267:
        x, y = to_27(lon, lat, code)
    else:
        x, y = Transformer.from_crs(crs.geodetic_crs, crs, always_xy=True).transform(lon, lat)
    answers["projected"].append({"code": code, "lon": lon, "lat": lat, "x": x, "y": y})
(ROOT / "web/src/data/answers.json").write_text(json.dumps(answers, indent=0, separators=(",", ":")))
for k in SITES:
    print(k, answers["sites"][k])
print(answers["sheltersAsSent"])
