"""Writes the invented sample files: four nightly builds, one build from the branch, and the edits of four planners.
Run: python tools/make_sample.py"""
import csv
import hashlib
import pathlib
import random
from datetime import date, datetime, timedelta

OUT = pathlib.Path(__file__).parent.parent / "src/editrescue/samples"
PARTS = ["pump seal kit", "drive shaft", "gate valve 4in", "bearing housing", "impeller", "control board", "motor 15kW", "coupling",
         "pressure sensor", "steel plate 8mm", "gasket set", "heat exchanger", "relief valve", "cable tray", "hydraulic hose", "gear box"]
SUPPLIERS = ["Norvane", "Kelm & Sohn", "Tarrow Steel", "Ostrava Motion", "Bluepine Valves", "Hexley"]
COLUMNS = ["company", "po_number", "po_line", "supplier", "part", "quantity", "open_value", "promised_date", "priority", "changed_at"]


def main():
    rng = random.Random(5)
    lines = []

    def order(company, po, n, when):
        supplier = rng.choice(SUPPLIERS)
        for i in range(n):
            lines.append({"company": company, "po_number": str(po), "po_line": f"{(i + 1) * 10:05d}", "supplier": supplier,
                          "part": rng.choice(PARTS), "quantity": str(rng.choice([2, 4, 6, 10, 12, 20, 40])),
                          "open_value": str(rng.randrange(400, 48000, 50)),
                          "promised_date": (date(2026, 3, 16) + timedelta(rng.randrange(40))).isoformat(),
                          "priority": rng.choice(["normal", "normal", "normal", "high"]), "changed_at": when})

    for po in (4500120, 4500131, 4500133, 4500140, 4500152, 4500158, 4500163, 4500170, 4500177, 4500185, 4500190):
        order("1000", po, rng.choice([2, 3, 3, 4, 5]), "2026-02-24T08:00")
    builds, truth = [], []

    def snapshot(when, trim=False):
        rows = sorted(lines, key=lambda r: (r["po_number"], r["po_line"], r["company"]))
        rows = [dict(r) for r in rows]
        if trim:
            for r in rows:
                r["po_line"] = r["po_line"].lstrip("0")
        builds.append((when, rows))
        truth.append((when, {(r["company"], r["po_number"], r["po_line"].lstrip("0")): i + 1 for i, r in enumerate(rows)}))

    def find(po, line, company="1000"):
        return next(r for r in lines if (r["company"], r["po_number"], int(r["po_line"])) == (company, str(po), line))

    def change(po, line, when, **what):
        find(po, line).update(what, changed_at=when)

    def pos(which):
        return [r for r in lines if r["po_number"] == str(which)]

    snapshot("2026-03-02T02:00")
    order("1000", 4500128, 2, "2026-03-02T11:00")
    change(4500133, 10, "2026-03-02T13:20", promised_date="2026-04-09")
    change(4500163, 20, "2026-03-02T15:00", quantity="24")
    snapshot("2026-03-03T02:00")
    order("1000", 4500161, 3, "2026-03-03T10:00")
    lines.remove(find(4500140, 10))  # received and closed
    change(4500152, 20, "2026-03-03T14:10", promised_date="2026-04-21", supplier="Hexley")
    change(4500170, 10, "2026-03-03T16:45", part="drive shaft mk2")
    snapshot("2026-03-04T02:00")
    order("1000", 4500125, 1, "2026-03-04T09:30")
    change(4500177, 20, "2026-03-04T12:00", promised_date="2026-03-27", priority="high")
    change(4500185, 10, "2026-03-04T13:30", quantity="8")
    snapshot("2026-03-05T02:00")
    # The branch: a second company with order numbers of its own that overlap, and an extract that drops leading zeros.
    for po in (4500120, 4500128, 4500140, 4500158, 4500170):
        order("2000", po, rng.choice([2, 3]), "2026-03-01T08:00")
    change(4500133, 20, "2026-03-05T09:10", promised_date="2026-05-04")
    change(4500120, 10, "2026-03-05T09:40", open_value="31250")
    change(4500190, 10, "2026-03-05T10:05", quantity="16", open_value="9900")
    snapshot("2026-03-05T14:00", trim=True)

    d = lambda po, line, n: (date.fromisoformat(find(po, line)["promised_date"]) + timedelta(n)).isoformat()
    # when, who, order, line, property, value
    edits = [
        ("2026-03-02T09:05", "planner 1", 4500133, 10, "promised_date", "2026-04-09"), ("2026-03-02T09:20", "planner 1", 4500140, 10, "note", "arrived, count pending"),
        ("2026-03-02T10:10", "planner 2", 4500152, 20, "promised_date", "2026-04-21"), ("2026-03-02T10:40", "planner 2", 4500152, 20, "expedite", "yes"),
        ("2026-03-02T13:15", "planner 3", 4500163, 20, "promised_date", "2026-04-02"), ("2026-03-02T14:00", "planner 3", 4500170, 10, "note", "supplier offers mk2"),
        ("2026-03-02T15:30", "planner 4", 4500185, 10, "expedite", "yes"), ("2026-03-02T16:10", "planner 4", 4500190, 10, "promised_date", "2026-03-30"),
        ("2026-03-03T08:50", "planner 1", 4500120, 10, "promised_date", "2026-04-14"), ("2026-03-03T09:15", "planner 1", 4500133, 20, "promised_date", "2026-04-20"),
        ("2026-03-03T09:40", "planner 2", 4500158, 10, "expedite", "yes"), ("2026-03-03T10:20", "planner 2", 4500177, 20, "promised_date", "2026-03-27"),
        ("2026-03-03T11:00", "planner 3", 4500131, 10, "priority", "high"), ("2026-03-03T13:05", "planner 3", 4500163, 10, "note", "split shipment agreed"),
        ("2026-03-03T14:45", "planner 4", 4500185, 20, "expedite", "yes"), ("2026-03-03T15:20", "planner 4", 4500128, 10, "note", "waiting for drawing"),
        ("2026-03-04T08:30", "planner 1", 4500133, 20, "expedite", "yes"), ("2026-03-04T09:10", "planner 1", 4500161, 20, "promised_date", "2026-04-28"),
        ("2026-03-04T09:55", "planner 2", 4500158, 10, "note", "air freight booked"), ("2026-03-04T10:30", "planner 2", 4500170, 20, "priority", "high"),
        ("2026-03-04T11:10", "planner 3", 4500190, 20, "expedite", "yes"), ("2026-03-04T14:20", "planner 3", 4500163, 20, "expedite", "yes"),
        ("2026-03-04T15:00", "planner 4", 4500185, 10, "promised_date", "2026-04-07"), ("2026-03-04T16:30", "planner 4", 4500177, 10, "note", "call on Friday"),
        ("2026-03-05T08:20", "planner 1", 4500120, 20, "expedite", "yes"), ("2026-03-05T08:45", "planner 2", 4500152, 10, "note", "certificate missing"),
        ("2026-03-05T09:30", "planner 2", 4500125, 10, "priority", "high"), ("2026-03-05T10:15", "planner 3", 4500131, 20, "expedite", "yes"),
        ("2026-03-05T11:00", "planner 3", 4500177, 20, "note", "dock 4"), ("2026-03-05T12:40", "planner 4", 4500190, 20, "note", "crane needed")]
    late = [("2026-03-05T14:35", "planner 2", 4500158, 10, "note", "air freight cancelled"),
            ("2026-03-05T14:50", "planner 4", 4500161, 10, "expedite", "yes")]
    assert all(pos(e[2]) for e in edits + late)

    def number_key(when, company, po, line):
        live = max((t for t, _ in truth[:-1] if t <= when))
        return f"L-{dict(truth)[live][company, str(po), str(line)]:04d}"

    def hash_of(r):
        return hashlib.sha256("|".join([r["company"], r["po_number"], r["po_line"].lstrip("0"), r["promised_date"]]).encode()).hexdigest()[:10]

    def hash_key(when, company, po, line):
        live = max((t for t, _ in builds[:-1] if t <= when))
        return next(hash_of(r) for r in dict(builds)[live] if (r["company"], r["po_number"], int(r["po_line"])) == (company, str(po), line))

    OUT.mkdir(exist_ok=True)
    for name, by_row, by_line in (("number", lambda i, r: f"L-{i + 1:04d}", number_key), ("hash", lambda i, r: hash_of(r), hash_key)):
        with open(OUT / f"{name}-builds.csv", "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["build", "line_key", *COLUMNS])
            for when, rows in builds:
                w.writerows([when, by_row(i, r), *(r[c] for c in COLUMNS)] for i, r in enumerate(rows))
        n = 0
        for part, rows in (("edits", edits), ("late", late)):
            with open(OUT / f"{name}-{part}.csv", "w", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(["edit_id", "edited_at", "edited_by", "key", "property", "value"])
                for when, who, po, line, prop, value in rows:
                    n += 1
                    w.writerow([f"e{n:03d}", when, who, by_line(when, "1000", po, line), prop, value])
    assert datetime.fromisoformat(edits[-1][0]) < datetime.fromisoformat(builds[-1][0])
    del d


if __name__ == "__main__":
    main()
