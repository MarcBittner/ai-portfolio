"""Writes the invented sample tables. The same seed gives the same files."""
import csv
import random
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from movedesk.tables import COLUMNS, Workdays  # noqa: E402

OUT = Path(__file__).parents[1] / "src" / "movedesk" / "sample"
rnd = random.Random(21)
wd = Workdays(date(2026, 3, 10))

SITES = {
    "J-301": ("Lakeland overpass", "FL", 28.04, -81.95), "J-302": ("Ocala distribution yard", "FL", 29.19, -82.14),
    "J-303": ("Macon rail spur", "GA", 32.84, -83.63), "J-304": ("Warner Robins ramp", "GA", 32.61, -83.60),
    "J-305": ("Augusta mill slab", "GA", 33.47, -82.01), "J-306": ("Columbia bus depot", "SC", 34.00, -81.03),
    "J-307": ("Charlotte parking deck", "NC", 35.23, -80.84), "J-308": ("Gastonia warehouse", "NC", 35.26, -81.18),
    "J-309": ("Dallas taxiway", "TX", 32.90, -97.04), "J-310": ("Waco interchange", "TX", 31.55, -97.15),
    "J-311": ("Jacksonville pier road", "FL", 30.33, -81.66), "J-312": ("Savannah container lot", "GA", 32.08, -81.09),
    "J-313": ("Greenville plant floor", "SC", 34.85, -82.39), "J-314": ("Spartanburg truck stop", "SC", 34.95, -81.93),
    "J-315": ("Raleigh school site", "NC", 35.78, -78.64), "J-316": ("Durham mall lot", "NC", 35.99, -78.90),
    "J-317": ("Houston bayou bridge", "TX", 29.76, -95.37), "J-318": ("San Antonio base road", "TX", 29.42, -98.49),
    "J-319": ("Orlando hotel slab", "FL", 28.54, -81.38), "J-320": ("Daytona strip mall", "FL", 29.21, -81.02),
    "J-321": ("Atlanta stadium lot", "GA", 33.75, -84.39), "J-322": ("Athens road base", "GA", 33.95, -83.38),
    "J-323": ("Fayetteville runway", "NC", 35.05, -78.88), "J-324": ("Wilmington dock", "NC", 34.23, -77.94),
    "J-325": ("Fort Myers condo pad", "FL", 26.64, -81.87), "J-326": ("Sarasota roadway", "FL", 27.34, -82.53),
    "J-327": ("Tallahassee depot", "FL", 30.44, -84.28), "J-328": ("Valdosta truck yard", "GA", 30.83, -83.28),
    "J-329": ("Austin office park", "TX", 30.27, -97.74), "J-330": ("Killeen barracks road", "TX", 31.12, -97.73),
    "J-331": ("Myrtle Beach plaza", "SC", 33.69, -78.89), "J-332": ("Florence rail yard", "SC", 34.20, -79.77),
    "J-333": ("Tampa cruise lot", "FL", 27.95, -82.46), "J-334": ("Plant City cold store", "FL", 28.02, -82.11),
    "J-335": ("Columbus armory", "GA", 32.46, -84.99), "J-336": ("LaGrange factory", "GA", 33.04, -85.03),
    "J-337": ("Pensacola hangar", "FL", 30.42, -87.22), "J-338": ("Corpus Christi quay", "TX", 27.80, -97.40),
    "J-339": ("Greensboro bus lane", "NC", 36.07, -79.79), "J-340": ("Winston mill", "NC", 36.10, -80.24),
    "J-341": ("Charleston gate road", "SC", 32.78, -79.93), "J-342": ("Beaufort bridge ramp", "SC", 32.43, -80.67),
    "J-343": ("Hickory strip mall", "NC", 35.73, -81.34),
}
# crew, tons a day, current job, first day, last day, days of tons left, then (job, first, last, ready) for what follows
CREWS = [
    ("Crew 01", 1100, "J-333", -9, 4, 5, ("J-334", 6, 12, 6)),
    ("Crew 02", 950, "J-319", -7, 6, 7, ("J-320", 8, 13, 8)),
    ("Crew 03", 1200, "J-309", -8, 4, 1, ("J-310", 6, 14, -3)),
    ("Crew 04", 1000, "J-317", -5, 7, 8, ("J-318", 9, 15, 9)),
    ("Crew 05", 900, "J-325", -9, 5, 6, ("J-326", 7, 13, 7)),
    ("Crew 06", 1050, "J-321", -6, 5, 6, ("J-322", 7, 13, 7)),
    ("Crew 07", 1000, "J-301", -10, 3, 0, ("J-302", 5, 12, -4)),
    ("Crew 08", 980, "J-327", -4, 8, 9, ("J-328", 10, 15, 10)),
    ("Crew 09", 800, "J-305", -9, 1, 6, ("J-306", 3, 9, 0)),
    ("Crew 10", 1000, "J-323", -8, 4, 4, ("J-324", 6, 12, 6)),
    ("Crew 11", 1150, "J-329", -6, 5, 6, ("J-330", 7, 13, 7)),
    ("Crew 12", 900, "J-303", -11, 2, 0, ("J-304", 8, 13, 8)),
    ("Crew 13", 1020, "J-315", -5, 6, 7, ("J-316", 8, 14, 8)),
    ("Crew 14", 970, "J-331", -7, 4, 4, ("J-332", 6, 12, 6)),
    ("Crew 15", 1080, "J-335", -8, 3, 4, ("J-336", 5, 11, 5)),
    ("Crew 16", 1000, "J-311", -10, 2, 0, ("J-312", 4, 11, 4)),
    ("Crew 17", 930, "J-337", -6, 7, 8, None),
    ("Crew 18", 990, "J-339", -7, 5, 6, ("J-340", 7, 13, 7)),
    ("Crew 19", 1010, "J-341", -6, 4, 5, ("J-342", 6, 12, 6)),
    ("Crew 20", 1000, "J-307", -10, 2, 0, ("J-308", 7, 13, 7)),
    ("Crew 21", 1040, "J-313", -8, 4, 5, ("J-314", 6, 12, 6)),
]
STOOD = {"Crew 07": 1, "Crew 12": 2, "Crew 20": 1, "Crew 10": 1, "Crew 14": 1}  # last working days without the engine
NEXT_TONS = {"J-306": 5400, "J-310": 9600, "J-302": 11800}


def iso(i):
    return wd.day(i).isoformat()


tables = {name: [] for name in COLUMNS}
jobs = {}
machines = {}
for n, (crew, rate, job, first, last, left, nxt) in enumerate(CREWS):
    serial = f"HB{4100 + n * 37}"
    machines[crew] = serial
    tables["calendar"].append([f"E-{500 + n * 2}", crew, job, iso(first), iso(last), 3])
    crushed, meter, stood = 0, 2000 + n * 311.5, STOOD.get(crew, 0)
    lat, lon = SITES[job][2:]
    for d in range(-9, first):  # the end of the job before this one
        hours = round(rnd.uniform(8.0, 10.0), 1)
        meter += hours
        tables["readings"].append([serial, iso(d), f"{meter:.1f}", round(hours * rnd.uniform(0.18, 0.32), 1), lat, lon])
    for d in range(first, 0):
        run = d < -stood
        hours = round(rnd.uniform(8.0, 10.0), 1) if run else round(rnd.uniform(0.0, 0.3), 1)
        idle = round(hours * (rnd.uniform(0.58, 0.64) if crew == "Crew 13" else rnd.uniform(0.18, 0.32)), 1)
        meter += hours
        if d >= -9 and not (crew == "Crew 05" and d >= -3):
            shown = meter - 900 if crew == "Crew 21" and d == -5 else meter  # one reading typed from the wrong machine
            tables["readings"].append([serial, iso(d), f"{shown:.1f}", idle, round(lat + rnd.uniform(-.004, .004), 4),
                                       round(lon + rnd.uniform(-.004, .004), 4)])
        if run and not (crew == "Crew 02" and d == -1) and not (crew == "Crew 05" and d >= -3):
            wobble = 0 if crew in ("Crew 03", "Crew 07", "Crew 09", "Crew 12", "Crew 20") else rnd.randrange(-6, 7) * 10
            tables["tons_log"].append([iso(d), crew, job, rate + wobble])
            crushed += rate + wobble
    # crews with no days left have crushed a little under or over the contract
    jobs[job] = crushed + left * rate - (rate * 3 // 10 if left else 0)
    if not left:
        jobs[job] = round(crushed / {"Crew 16": 1.06}.get(crew, 0.995), -1)
    tables["jobs"].append([job, *SITES[job], int(jobs[job]), iso(first)])
    if nxt:
        j, a, b, ready = nxt
        tables["calendar"].append([f"E-{501 + n * 2}", crew, j, iso(a), iso(b), 1])
        tables["jobs"].append([j, *SITES[j], NEXT_TONS.get(j, int((b - a) * rate + rate // 2)), iso(ready)])
tables["jobs"].append(["J-343", *SITES["J-343"], 5600, iso(-2)])
machines["Crew 18"], machines["Crew 19"] = machines["Crew 19"], machines["Crew 18"]
tables["machines"] = [[c, s, rnd.choice(["Jaw crusher 100 t", "Impact crusher 120 t"])] for c, s in machines.items()]
tables["time_off"] = [["Crew 10", "Crusher operator", iso(-1), iso(2)], ["Crew 04", "Loader operator", iso(1), iso(2)],
                      ["Crew 17", "Crusher operator", iso(12), iso(14)]]
for name, rows in tables.items():
    rows.sort(key=lambda r: [str(x) for x in r[:3]])
    with open(OUT / f"{name}.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLUMNS[name])
        w.writerows(rows)
