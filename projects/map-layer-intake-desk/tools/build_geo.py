"""Build the public map data once: python tools/build_geo.py DOWNLOADS

DOWNLOADS holds, from www2.census.gov/geo/tiger/TIGER2023 (public domain), the unzipped folders
u_tl_2023_{06089,06103}_{areawater,roads}, and from cdn.proj.org the file us_noaa_conus.tif (NOAA NADCON,
public domain) as c.tif. Needs pyshp, shapely, pyproj, tifffile and imagecodecs. The output is committed.
"""

import json
import math
import struct
import sys
from pathlib import Path

import shapefile
import tifffile
from pyproj import Transformer
from shapely.geometry import LineString, box, mapping, shape
from shapely.ops import transform, unary_union

SRC = Path(sys.argv[1])
OUT = Path(__file__).resolve().parents[1] / "web/public/data"
STUDY = box(-122.42, 40.16, -122.14, 40.61)
to_m = Transformer.from_crs(4269, 26910, always_xy=True).transform
to_deg = Transformer.from_crs(26910, 4269, always_xy=True).transform
GRID_SCALE = 0.0002  # arc-seconds per step, about 6 mm


def records(kind):
    for county in ("06089", "06103"):
        reader = shapefile.Reader(str(SRC / f"u_tl_2023_{county}_{kind}/tl_2023_{county}_{kind}.shp"))
        for sr in reader.iterShapeRecords():
            yield sr.record, shape(sr.shape.__geo_interface__)


def rounded(geom, digits=5):
    def walk(c):
        return [round(c[0], digits), round(c[1], digits)] if isinstance(c[0], float) else [walk(x) for x in c]

    g = mapping(geom)
    return {"type": g["type"], "coordinates": walk(json.loads(json.dumps(g["coordinates"])))}


river = unary_union([g for r, g in records("areawater") if "Sacramento Riv" in (r["FULLNAME"] or "")])
river = river.intersection(STUDY)
river_m = transform(to_m, river)

# The exercise zone is invented: the real river widened by an amount that changes along its course.
steps = []
for i in range(92):
    lat0 = 40.165 + i * 0.0048
    band = transform(to_m, box(-122.5, lat0, -122.1, lat0 + 0.0052))
    part = river_m.intersection(band)
    if not part.is_empty:
        width = 620 + 260 * math.sin(i / 5.1) + 170 * math.sin(i / 2.3 + 1)
        steps.append(part.buffer(width))
zone_m = unary_union(steps).buffer(160).buffer(-160).simplify(9)
if zone_m.geom_type == "MultiPolygon":
    zone_m = max(zone_m.geoms, key=lambda g: g.area)
zone_m = type(zone_m)(zone_m.exterior)
zone = transform(to_deg, zone_m)

main, local = [], []
edge = zone_m.boundary.buffer(900)
near = zone_m.buffer(500)
for r, g in records("roads"):
    if not g.intersects(STUDY):
        continue
    is_main = r["MTFCC"] in ("S1100", "S1200")
    if not is_main and r["MTFCC"] != "S1400":
        continue
    line = transform(to_m, g.intersection(STUDY))
    if not is_main and not (line.intersects(near) or line.intersects(edge)):
        continue
    line = line.simplify(6)
    parts = line.geoms if hasattr(line, "geoms") else [line]
    for part in parts:
        if isinstance(part, LineString) and part.length > 40:
            coords = [[round(x, 5), round(y, 5)] for x, y in (to_deg(*p) for p in part.coords)]
            (main if is_main else local).append({"n": r["FULLNAME"] or "", "c": coords})

OUT.mkdir(parents=True, exist_ok=True)
study = {
    "zone": rounded(zone, 6),
    "river": rounded(transform(to_deg, river_m.simplify(5))),
    "main": main,
    "local": [r["c"] for r in local],
}
(OUT / "study.json").write_text(json.dumps(study, separators=(",", ":")))

with tifffile.TiffFile(SRC / "c.tif") as tif:
    lat_off, lon_off = tif.pages[0].asarray() if tif.pages[0].asarray().ndim == 3 else tif.asarray()[:2]
rows, cols = lat_off.shape
values = [round(float(v) / GRID_SCALE) for band in (lat_off, lon_off) for row in band for v in row]
assert max(map(abs, values)) < 32768
(OUT / "nadcon.bin").write_bytes(struct.pack(f"<{len(values)}h", *values))
print("grid", rows, cols, "zone area km2", round(zone_m.area / 1e6, 1), "main", len(main), "local", len(local))
print([(p.name, p.stat().st_size) for p in OUT.iterdir()])
