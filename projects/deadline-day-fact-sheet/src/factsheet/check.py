"""The counts behind "How we checked": 200 medical records, and 60 disagreements with known truth."""
import json
import random
import sqlite3
from collections import namedtuple

from .sheet import FACTS, RULES, fact_reads, make_sheet, oldest, to_bytes
from .store import Store, read_files, sql
from .usual import usual_sheet

RECORDS = 200
KINDS = ["none", "one", "many", "newer", "older", "severe", "harmless", "just_now"]
HARMLESS = ["Routine check. Nothing found.", "Blister on the right foot, taped.", "Slept badly, no complaint."]
SEVERE = ["Suspected fracture of the left wrist. Imaging ordered.", "Knee gave way in the drill. Surgeon called.",
          "Head contact, held out under the head injury protocol."]
PLAIN = ["Tight calf, stretched.", "Lower back stiffness after travel.", "Sore shoulder, iced.",
         "Right ankle, mild sprain."]

Decision = namedtuple("Decision", "value verdicts")


def records(seed=7):
    """200 medical records. The first is an empty one, the baseline the others are compared with."""
    rng = random.Random(seed)
    out = []
    for i in range(RECORDS):
        kind = KINDS[i % len(KINDS)]
        count = {"none": 0, "many": rng.randint(4, 12)}.get(kind, 1)
        lines = []
        for n in range(count):
            hour = {"newer": rng.randint(12, 13), "older": rng.randint(6, 9), "just_now": 14}.get(
                kind, rng.randint(7, 13))
            day = 4 if kind in ("newer", "just_now") else rng.randint(1, 4)
            stamp = f"2027-02-{day:02d}T{hour:02d}:{0 if kind == 'just_now' else rng.randint(0, 59):02d}"
            pool = {"severe": SEVERE, "harmless": HARMLESS}.get(kind, PLAIN + SEVERE + HARMLESS)
            line = {"id": f"x-{i}-{n}", "player": "A", "entered": stamp, "note": rng.choice(pool)}
            if rng.random() < 0.2:
                line["fact"], line["value"] = rng.choice([("height", 75.5), ("minutes", 22.0), ("pay", 17.0)])
            lines.append(line)
        out.append({"kind": kind, "lines": lines})
    return out


def medical_file(lines):
    return json.dumps({"source": "treatment_log", "received": RULES["now"], "lines": lines})


def two_hundred(folder, maker=None, readers=("scout", "coach", "doctor"), control=True):
    """Makes each reader's whole sheet once per record and counts the sheets that differ from the first."""
    store = Store.build(folder / "records.db")
    if maker is None:
        reads = fact_reads(store)
        maker = lambda s, r: make_sheet(s, r, reads)  # noqa: E731
    changed = dict.fromkeys(readers, 0)
    first, usual_first, usual_changed, made = {}, None, 0, 0
    for record in records():
        store.set_medical(medical_file(record["lines"]))
        made += 1
        for reader in readers:
            answer = to_bytes(maker(store, reader))
            changed[reader] += answer != first.setdefault(reader, answer)
        if control:
            usual = to_bytes(usual_sheet(store))
            usual_first = usual_first or usual
            usual_changed += usual != usual_first
    return {"records": made, "changed": changed, "usual_changed_scout": usual_changed if control else None}


def deliver_camera_file(store):
    """Last night's camera file arrives, and everything is built again from the files."""
    files = read_files()
    cameras = json.loads(files["arena_cameras"])
    cameras["lines"].append({"id": "c-game-5", "player": "A", "fact": "distance", "question": "game-5",
                             "value": 2.52, "as_of": "2027-02-03T22:15", "entered": "2027-02-04T14:10"})
    files["arena_cameras"] = json.dumps(cameras)
    Store.build(store.path, files)


def decide(claims, asks, owner, max_age_hours, now):
    """Runs choose.sql, the same file the sheet runs, over the given claims."""
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript(sql("schema"))
    for c in claims:
        con.execute(
            "INSERT INTO claim_shared VALUES (?, 'A', 'f', ?, ?, ?, NULL, ?, ?, ?, ?, ?, '', '')",
            (c["id"], c["question"], c["value"], c.get("out_of"), c["source"], c.get("copy_of"),
             c.get("replaces"), c.get("entered", c["as_of"]), c["as_of"]))
    rows = con.execute(sql("choose"), {"player": "A", "fact": "f", "asks": asks, "owner": owner,
                                       "oldest": oldest(now, max_age_hours)}).fetchall()
    con.close()
    used = next((r["value"] for r in rows if r["used"]), None)
    return Decision(used, {r["claim_id"]: r["verdict"] for r in rows})


SHARED_FACTS = ("minutes", "threes", "pay", "height")
SOURCE_ORDER = ["game_record", "cameras", "contracts", "measurements", "salary_site", "scout_notes"]
SCENARIOS = ["other_question", "correction", "copy_of_copy", "correction_first", "owner_too_old",
             "owner_missing", "one_origin", "double_correction", "owner_typo", "correction_not_linked",
             "newer_and_wrong", "copy_not_recorded", "old_but_right"]


def case(rng, player, number):
    """One disagreement. The maker knows the true value; the claims do not carry it."""
    fact = rng.choice(SHARED_FACTS)
    kind = rng.choice(SCENARIOS)
    rule = FACTS[fact]
    owner, asks = rule["owner"], rule["asks"]
    others = [s for s in SOURCE_ORDER if s != owner]
    rng.shuffle(others)
    a, b, c = others[:3]
    truth = rng.randint(200, 800) / 10
    wrong = round(truth + rng.choice([-1, 1]) * rng.randint(5, 30) / 10, 1)
    now = RULES["now"]
    fresh = f"2027-02-04T{rng.randint(6, 9):02d}:00"
    later = f"2027-02-04T{rng.randint(11, 13):02d}:00"
    old = oldest(now, rule["max_age_hours"] + 200)
    claims = []

    def add(cid, value, source, as_of=fresh, question=asks, **kw):
        claims.append({"id": f"{number}-{cid}", "value": value, "source": source, "question": question,
                       "as_of": as_of, **{k: f"{number}-{v}" if k in ("copy_of", "replaces") else v
                                          for k, v in kw.items()}})

    if kind == "other_question":
        add("o", truth, owner)
        add("x", wrong, a, later, question="another question")
    elif kind in ("correction", "correction_first"):
        add("o", wrong, owner, "2027-02-03T22:00", **({"entered": later} if kind == "correction_first" else {}))
        add("f", truth, owner, replaces="o")
        add("c", wrong, a, later, copy_of="o")
    elif kind == "copy_of_copy":
        add("o", truth, owner)
        add("s", wrong, a)
        add("c", wrong, b, copy_of="s")
        add("d", wrong, c, later, copy_of="c")
    elif kind == "owner_too_old":
        add("o", wrong, owner, old)
        add("s", truth, a, later)
    elif kind == "owner_missing":
        add("s", truth, a)
        add("c", truth, b, later, copy_of="s")
        add("t", wrong, c)
    elif kind == "one_origin":
        add("s", wrong, a)
        add("c", wrong, b, later, copy_of="s")
        add("d", wrong, c, later, copy_of="s")
    elif kind == "double_correction":
        add("o", wrong, owner, "2027-02-03T20:00")
        add("f", round(wrong + 0.1, 1), owner, "2027-02-03T23:00", replaces="o")
        add("g", truth, owner, replaces="f")
        add("c", wrong, a, later, copy_of="o")
    elif kind == "owner_typo":
        add("o", wrong, owner)
        add("s", truth, a, later)
        add("t", truth, b, later)
    elif kind == "correction_not_linked":
        add("o", wrong, owner, "2027-02-03T22:00")
        add("f", truth, owner)
    elif kind == "newer_and_wrong":
        add("o", truth, owner)
        add("s", wrong, a, later)
    elif kind == "copy_not_recorded":
        add("o", truth, owner)
        add("s", wrong, a)
        add("c", wrong, b, later)
    else:
        add("o", truth, owner, old)
        add("s", wrong, a, later)
    return {"player": player, "fact": fact, "kind": kind, "claims": claims}, truth


def made(seed, first=0):
    rng = random.Random(seed)
    return [case(rng, f"made-up player {(first + i) % 20 + 1}", first + i) for i in range(30)]


def cases(seed, first=0):
    return [c for c, _ in made(seed, first)]


def newest_wins(claims):
    return max(claims, key=lambda c: c.get("entered", c["as_of"]))["value"]


def fixed_order(claims):
    return min(sorted(claims, key=lambda c: c.get("entered", c["as_of"]), reverse=True),
               key=lambda c: SOURCE_ORDER.index(c["source"]))["value"]


def grade(answer, truth):
    return "open" if answer is None else "right" if answer == truth else "wrong"


BUILD_SEED, FINAL_SEED = 1, 2027


def disagreements():
    out = {"players": 0}
    players = set()
    for part, seed, first in (("build", BUILD_SEED, 0), ("final", FINAL_SEED, 30)):
        tally = {way: {"right": 0, "wrong": 0, "open": 0} for way in ("rules", "newest", "order")}
        for c, truth in made(seed, first):
            players.add(c["player"])
            rule = FACTS[c["fact"]]
            got = decide(c["claims"], rule["asks"], rule["owner"], rule["max_age_hours"], RULES["now"]).value
            tally["rules"][grade(got, truth)] += 1
            tally["newest"][grade(newest_wins(c["claims"]), truth)] += 1
            tally["order"][grade(fixed_order(c["claims"]), truth)] += 1
        out[part] = tally
    out["players"] = len(players)
    return out
