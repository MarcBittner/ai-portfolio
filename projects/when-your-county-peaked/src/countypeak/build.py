"""Download the public files, count, lay out, and write the one file the app serves.

    pip install -e ".[data]" && python -m countypeak.build

Writes src/countypeak/data/atlas.json and data/sources.json (address, date and SHA-256 of each file).
Downloads are kept in data/raw/, which is not committed. A refused address stops the build.
"""
import csv
import datetime
import hashlib
import io
import json
import tarfile
import urllib.request
from pathlib import Path

from . import geo, layout, partiv
from .rules import YEARS, facts, history, peak

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = Path(__file__).parent / "data" / "atlas.json"
CENSUS = "https://www2.census.gov/"

SOURCES = {
    "cencounts.csv": "https://data.nber.org/census/population/cencounts/cencounts.csv",
    "co-est2009-alldata.csv": CENSUS + "programs-surveys/popest/datasets/2000-2009/counties/totals/"
    "co-est2009-alldata.csv",
    "co-est00int-tot.csv": CENSUS + "programs-surveys/popest/datasets/2000-2010/intercensal/county/co-est00int-tot.csv",
    "CenPop2020_Mean_CO.txt": CENSUS + "geo/docs/reference/cenpop2020/county/CenPop2020_Mean_CO.txt",
    "book-1790-1990.pdf": CENSUS + "library/publications/decennial/1990/population-of-states-and-counties-us-1790-1990/"
    "population-of-states-and-counties-of-the-united-states-1790-1990.pdf",
    "us-atlas-3.0.1.tgz": "https://registry.npmjs.org/us-atlas/-/us-atlas-3.0.1.tgz",
    "cb_2020_us_county_5m.zip": CENSUS + "geo/tiger/GENZ2020/kml/cb_2020_us_county_5m.zip",
}

FRAMES = {
    # W x H drawing units; `base` is the foot of the piles, `margin` the space left of the first column.
    "wide": {"W": 1200, "H": 560, "base": 500, "margin": 24, "gap": 10, "packGap": 4},
    "narrow": {"W": 390, "H": 440, "base": 400, "margin": 0, "gap": 3, "packGap": 1},
}


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    listed = ROOT / "data" / "sources.json"
    known = {s["file"]: s for s in json.loads(listed.read_text())} if listed.exists() else {}
    out = []
    for name, url in SOURCES.items():
        path = RAW / name
        fetched = known.get(name, {}).get("fetched")
        if not path.exists():
            with urllib.request.urlopen(url, timeout=120) as reply:
                path.write_bytes(reply.read())
            fetched = None
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if known.get(name, {}).get("sha256") != digest:
            fetched = None
        out.append({"file": name, "url": url, "fetched": fetched or datetime.date.today().isoformat(),
                    "sha256": digest})
    listed.write_text(json.dumps(out, indent=1) + "\n")
    return out


def _table(name, column):
    """{FIPS: count} for the county rows of a Census CSV."""
    with open(RAW / name, encoding="latin-1", newline="") as f:
        return {r["STATE"].zfill(2) + r["COUNTY"].zfill(3): int(r[column])
                for r in csv.DictReader(f) if int(r["COUNTY"]) and r[column].isdigit()}


def read_old(text):
    """{FIPS: ten counts, 1900 to 1990}. A dot means not counted. Codes ending 000 are states."""
    out = {}
    for r in csv.DictReader(io.StringIO(text)):
        fips = r["fips"].strip()
        if not fips.endswith("000"):
            values = (r[f"pop{y}"].strip() for y in YEARS[:10])
            out[fips] = [int(v) if v.isdigit() and int(v) else None for v in values]
    return out


def read_2020(text):
    return {r["STATEFP"] + r["COUNTYFP"]: int(r["POPULATION"])
            for r in csv.DictReader(io.StringIO(text)) if r["STATEFP"] != "72"}


def read_counts():
    old = read_old((RAW / "cencounts.csv").read_text(encoding="latin-1"))
    c2000 = _table("co-est2009-alldata.csv", "CENSUS2000POP")
    c2010 = _table("co-est00int-tot.csv", "CENSUS2010POP")
    now = read_2020((RAW / "CenPop2020_Mean_CO.txt").read_text(encoding="utf-8-sig"))
    return {f: history(f, old, c2000, c2010, n) for f, n in sorted(now.items())}


def _flat(points):
    """Quarter units, each point as its step from the one before."""
    out, last = [], (0, 0)
    for x, y in points:
        q = (round(x * 4), round(y * 4))
        out += [q[0] - last[0], q[1] - last[1]]
        last = q
    return out


def read_shapes(codes):
    with tarfile.open(RAW / "us-atlas-3.0.1.tgz") as tar:
        topology = json.load(tar.extractfile("package/counties-albers-10m.json"))
    plain = geo.decode_arcs(topology)
    thin = [geo.simplify(a, 0.45) for a in plain]
    geometries = [g for g in topology["objects"]["counties"]["geometries"] if g["id"] in codes or g["id"] == "02261"]
    shapes = {g["id"]: geo.rings_of(g, thin, plain) for g in geometries}
    kml = geo.read_kml((RAW / "cb_2020_us_county_5m.zip").read_bytes())
    whole = shapes.pop("02261")

    def from_kml(code, project, tolerance):
        rings = [geo.simplify(r + r[:1], tolerance)[:-1] for r in
                 ([project(*p) for p in ring] for ring in kml[code]["rings"])]
        rings = sorted((r for r in rings if len(r) >= 3), key=lambda r: -abs(geo.area(r)))
        return rings[:1] + [r for r in rings[1:] if abs(geo.area(r)) > 0.6]

    for code in ("02063", "02066"):
        shapes[code] = from_kml(code, geo.alaska, 0.45)
    # Cities so small that us-atlas keeps no outline of them.
    for code in sorted(codes):
        if not shapes[code]:
            shapes[code] = from_kml(code, geo.lower48, 0.05)

    # The two new areas must land where the old one was, or the projection is wrong.
    def box(rings):
        xs, ys = zip(*(p for r in rings for p in r))
        return min(xs), min(ys), max(xs), max(ys)

    for new, old in zip(box(shapes["02063"] + shapes["02066"]), box(whole)):
        if abs(new - old) > 3:
            raise SystemExit(f"Alaska split does not fit the old outline: {new:.1f} against {old:.1f}")
    return shapes, geo.state_lines(geometries, thin), kml


def lay_out(frame, top, now):
    columns = (frame["W"] - 2 * frame["margin"]) / len(YEARS)
    centers = [frame["margin"] + columns * (i + 0.5) for i in range(len(YEARS))]
    column = [YEARS.index(t) for t in top]
    base = frame["base"]
    radius, xs, ys = layout.piles(column, range(len(top)), centers, columns - frame["gap"], base, base - 24)
    k, px, py = layout.pack(column, now, centers, columns - frame["packGap"], base, base - 24)
    return {"W": frame["W"], "H": frame["H"], "base": base, "columns": [round(c, 2) for c in centers],
            "radius": round(radius, 3), "k": k,
            "pile": [round(v, 2) for xy in zip(xs, ys) for v in xy],
            "people": [round(v, 2) for xy in zip(px, py) for v in xy]}


def build():
    sources = download()
    counts = read_counts()
    shapes, borders, kml = read_shapes(set(counts))
    names = {f: (kml[f]["name"], kml[f]["name"].endswith(" city")) for f in counts}
    since = partiv.match(partiv.read_pdf(RAW / "book-1790-1990.pdf"), names)
    codes = list(counts)
    states = sorted({kml[f]["state"] for f in codes})
    counties = [{"counts": counts[f], "since": since.get(f)} for f in codes]
    top = [peak(c["counts"]) for c in counties]
    atlas = {
        "facts": facts(counties),
        "sources": sources,
        "states": states,
        "counties": [[f, kml[f]["name"], states.index(kml[f]["state"]), counts[f], since.get(f)] for f in codes],
        "rings": [[_flat(r) for r in shapes[f]] for f in codes],
        "borders": [_flat(line) for line in borders],
        "layout": {name: lay_out(frame, top, [counts[f][-1] for f in codes]) for name, frame in FRAMES.items()},
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(atlas, separators=(",", ":")) + "\n")
    return atlas


if __name__ == "__main__":
    print(json.dumps(build()["facts"]))
