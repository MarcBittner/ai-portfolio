"""Practice go-live readiness. Every practice, row and control here is made up."""
import random
import sqlite3
from datetime import date, timedelta

TODAY = date(2026, 12, 30)

PRACTICES = {
    "juniper": {"name": "Juniper Heart Group", "doctors": 6, "sites": 2, "stack": "Cloud EHR, separate billing vendor, echo archive", "golive": date(2027, 1, 25),
                "seed": 7, "encounters": 240, "faults": {"dup": 9, "provider": 14, "mrn": 5, "orphan": 6, "cpt": 4, "unsigned": 7}, "open": ["baa", "mfa", "audit"], "no_mfa": 4},
    "bayfield": {"name": "Bayfield Cardiology Associates", "doctors": 11, "sites": 4, "stack": "Server-based EHR, in-house billing, two imaging vendors", "golive": date(2027, 2, 15),
                 "seed": 11, "encounters": 420, "faults": {"dup": 22, "provider": 31, "mrn": 12, "orphan": 15, "cpt": 9, "unsigned": 18}, "open": ["mfa", "access", "vpn", "audit", "downtime"], "no_mfa": 17},
    "cedar": {"name": "Cedar Point Vascular", "doctors": 3, "sites": 1, "stack": "Cloud EHR with built-in billing", "golive": date(2027, 1, 18),
              "seed": 3, "encounters": 110, "faults": {"dup": 0, "provider": 3, "mrn": 1, "orphan": 0, "cpt": 0, "unsigned": 2}, "open": ["downtime"], "no_mfa": 0},
}

CONTROLS = {
    "baa": ("Business associate agreement signed", "Legal", 10),
    "mfa": ("Every user signs in through SSO with MFA", "Security", 5),
    "access": ("Least-privilege access review done", "Security", 4),
    "vpn": ("Interface traffic encrypted end to end", "Infrastructure", 8),
    "audit": ("Audit logs reach the central log store", "Infrastructure", 6),
    "downtime": ("Downtime procedure rehearsed with the front desk", "Practice operations", 3),
}

CPT = {"93000": ("ECG", 45), "93306": ("Echo", 420), "93015": ("Stress test", 210), "99214": ("Office visit", 135), "93458": ("Cath", 1180)}

CHECKS = {
    "dup": {"title": "Same visit sent twice", "feed": "Schedule and registration (HL7 SIU, ADT)", "blocking": True, "fix": "Keep one of each, re-point its charges",
            "sql": "SELECT e.id, e.mrn, e.provider, e.day FROM encounter e\nWHERE e.mrn <> '' AND e.id > (SELECT MIN(id) FROM encounter k\n              WHERE k.mrn = e.mrn AND k.provider = e.provider AND k.day = e.day)"},
    "provider": {"title": "Provider code with no crosswalk row", "feed": "Schedule (HL7 SIU)", "blocking": True, "fix": "Add the missing crosswalk rows",
                 "sql": "SELECT e.id, e.mrn, e.provider, e.day FROM encounter e\nLEFT JOIN crosswalk x ON x.code = e.provider\nWHERE x.code IS NULL"},
    "mrn": {"title": "Visit with no medical record number", "feed": "Registration (HL7 ADT)", "blocking": True, "fix": "Hold the visit and its charges",
            "sql": "SELECT id, mrn, provider, day FROM encounter WHERE mrn = ''"},
    "orphan": {"title": "Charge with no visit", "feed": "Charges (HL7 DFT)", "blocking": True, "fix": "Hold until the visit arrives",
               "sql": "SELECT c.id, c.encounter_id, c.cpt, c.amount FROM charge c\nLEFT JOIN encounter e ON e.id = c.encounter_id\nWHERE e.id IS NULL"},
    "cpt": {"title": "Procedure code that is not five digits", "feed": "Charges (HL7 DFT)", "blocking": True, "fix": "Return to the billing vendor",
            "sql": "SELECT id, encounter_id, cpt, amount FROM charge\nWHERE cpt NOT GLOB '[0-9][0-9][0-9][0-9][0-9]'"},
    "unsigned": {"title": "Imaging study without a signed report", "feed": "Imaging results (HL7 ORU)", "blocking": False, "fix": "Send to the reading queue",
                 "sql": "SELECT id, mrn, modality, day FROM study WHERE signed = 0"},
}


def build(key):
    p = PRACTICES[key]
    rng = random.Random(p["seed"])
    f = p["faults"]
    db = sqlite3.connect(":memory:")
    db.executescript(
        "CREATE TABLE crosswalk(code TEXT PRIMARY KEY);"
        "CREATE TABLE encounter(id TEXT PRIMARY KEY, mrn TEXT, provider TEXT, day TEXT);"
        "CREATE TABLE charge(id TEXT PRIMARY KEY, encounter_id TEXT, cpt TEXT, amount INTEGER);"
        "CREATE TABLE study(id TEXT PRIMARY KEY, mrn TEXT, modality TEXT, day TEXT, signed INTEGER);"
    )
    known = [f"DR{i:02d}" for i in range(1, p["doctors"] + 1)]
    db.executemany("INSERT INTO crosswalk VALUES (?)", [(c,) for c in known])
    enc = []
    for i in range(p["encounters"]):
        day = (date(2026, 11, 2) + timedelta(days=rng.randrange(40))).isoformat()
        enc.append([f"E{i:04d}", f"M{1000 + i}", rng.choice(known), day])
    for i, row in enumerate(rng.sample(enc, f["provider"] + f["mrn"])):
        if i < f["provider"]:
            row[2] = "LOCUM" + str(1 + i % 2)
        else:
            row[1] = ""
    copies = [[f"E9{i:03d}", *row[1:]] for i, row in enumerate(rng.sample([r for r in enc if r[1] and r[2] in known], f["dup"]))]
    db.executemany("INSERT INTO encounter VALUES (?,?,?,?)", enc + copies)
    charges = []
    for row in enc + copies:
        code = rng.choice(list(CPT))
        charges.append([f"C{len(charges):04d}", row[0], code, CPT[code][1]])
    picked = rng.sample(charges[: p["encounters"]], f["orphan"] + f["cpt"])
    for i, c in enumerate(picked):
        if i < f["orphan"]:
            c[1] = f"E8{i:03d}"
        else:
            c[2] = c[2][:4] + "X"
    db.executemany("INSERT INTO charge VALUES (?,?,?,?)", charges)
    studies = [[f"S{i:03d}", f"M{1000 + i}", rng.choice(["Echo", "Nuclear", "CT"]), "2026-12-14", 0 if i < f["unsigned"] else 1] for i in range(f["unsigned"] + 40)]
    db.executemany("INSERT INTO study VALUES (?,?,?,?,?)", studies)
    return db


def apply_fix(db, key):
    ids = [r[0] for r in db.execute(CHECKS[key]["sql"])]
    marks = [(i,) for i in ids]
    if key == "dup":
        for i in ids:
            db.execute("UPDATE charge SET encounter_id = (SELECT MIN(k.id) FROM encounter k, encounter e WHERE e.id = ? AND k.mrn = e.mrn AND k.provider = e.provider AND k.day = e.day) WHERE encounter_id = ?", (i, i))
        # A re-sent visit carries the same charge again; keep one per visit.
        db.execute("DELETE FROM charge WHERE id NOT IN (SELECT MIN(id) FROM charge GROUP BY encounter_id)")
        db.executemany("DELETE FROM encounter WHERE id = ?", marks)
    elif key == "provider":
        db.execute("INSERT OR IGNORE INTO crosswalk SELECT DISTINCT provider FROM encounter")
    elif key == "mrn":
        db.executemany("DELETE FROM encounter WHERE id = ?", marks)
    elif key in ("orphan", "cpt"):
        db.executemany("DELETE FROM charge WHERE id = ?", marks)
    else:
        db.executemany("UPDATE study SET signed = 1 WHERE id = ?", marks)


LOADABLE = """SELECT c.id, c.encounter_id, e.day, e.provider, c.cpt, c.amount FROM charge c
JOIN encounter e ON e.id = c.encounter_id
JOIN crosswalk x ON x.code = e.provider
WHERE e.mrn <> '' AND c.cpt GLOB '[0-9][0-9][0-9][0-9][0-9]'
ORDER BY c.id"""


def assess(key, fixes=(), done=(), golive=None):
    p = PRACTICES[key]
    db = build(key)
    for fix in CHECKS:
        if fix in fixes:
            apply_fix(db, fix)
    checks = []
    for k, c in CHECKS.items():
        cur = db.execute(c["sql"])
        rows = cur.fetchall()
        checks.append({"id": k, **c, "fixed": k in fixes, "count": len(rows), "columns": [d[0] for d in cur.description], "sample": rows[:5]})
    controls = []
    by_owner = {}
    for k, (title, owner, days) in CONTROLS.items():
        ok = k not in p["open"] or k in done
        if not ok:
            by_owner[owner] = by_owner.get(owner, 0) + days
        note = f"{p['no_mfa']} users still sign in with a password only" if k == "mfa" and not ok else ""
        controls.append({"id": k, "title": title, "owner": owner, "days": days, "done": ok, "note": note})
    target = golive or p["golive"]
    # Owners work in parallel; one owner's items run one after another.
    earliest = TODAY + timedelta(days=max(by_owner.values(), default=0))
    blockers = [f"{c['title']}: {c['count']} rows" for c in checks if c["blocking"] and c["count"]]
    blockers += [f"{c['title']} ({c['owner']}, {c['days']} days)" for c in controls if not c["done"]]
    if not blockers and target >= TODAY:
        status = "Ready"
    elif target >= earliest:
        status = "On track"
    else:
        status = "At risk"
    loaded = db.execute(LOADABLE).fetchall()
    sent = build(key).execute("SELECT COALESCE(SUM(amount), 0) FROM charge").fetchone()[0]
    by_service = {}
    for r in loaded:
        by_service[CPT[r[4]][0]] = by_service.get(CPT[r[4]][0], 0) + r[5]
    total = sum(r[5] for r in loaded)
    return {
        "id": key, "name": p["name"], "doctors": p["doctors"], "sites": p["sites"], "stack": p["stack"], "golive": target.isoformat(),
        "earliest": earliest.isoformat(), "status": status, "blockers": blockers, "checks": checks, "controls": controls,
        "warehouse": {"rows": len(loaded), "loaded": total, "held": sent - total, "by_service": sorted(by_service.items(), key=lambda x: -x[1])},
    }


def report(a):
    lines = [f"Go-live readiness: {a['name']} (made-up practice)", f"Status: {a['status']}. Target {a['golive']}; earliest possible for open controls {a['earliest']}."]
    lines.append("Open before go-live:" if a["blockers"] else "Nothing open that blocks go-live.")
    lines += [f"- {b}" for b in a["blockers"]]
    warn = [c for c in a["checks"] if not c["blocking"] and c["count"]]
    lines += [f"Watch: {c['title'].lower()}: {c['count']}" for c in warn]
    w = a["warehouse"]
    lines.append(f"Warehouse: {w['rows']} charges load (${w['loaded']:,}); ${w['held']:,} of what was sent is held back or was sent twice.")
    return "\n".join(lines)


def csv_export(key, fixes):
    db = build(key)
    for fix in CHECKS:
        if fix in fixes:
            apply_fix(db, fix)
    out = ["charge_id,encounter_id,service_day,provider,cpt,amount"]
    out += [",".join(str(v) for v in r) for r in db.execute(LOADABLE)]
    return "\n".join(out) + "\n"
