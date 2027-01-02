"""240 made-up half years with the truth written down first, to count how often the search is right.

    python -m rulefinder.count practice 14 0 40 out.json    (half, N, first, last, result file)
    python -m rulefinder.count choose DIR                   (reads the practice files, prints the rules)
    python -m rulefinder.count report DIR                   (reads the test files, writes count.json)

Even numbers are the practice half, odd numbers the test half.
"""

import json
import random
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

from rulefinder import analyze, store, world

HERE = Path(__file__).parent
KINDS = ["change"] * 6 + ["fault"] * 2 + ["newsite"] * 2 + ["nothing"] * 2
TESTS = ["T-118", "T-204", "T-216", "T-310", "T-412"]
MONDAYS = [date(2026, 8, 3) + timedelta(weeks=i) for i in range(23)]
WITHIN_DAYS = 42


def half_year(number):
    """Half year `number` of 240. Numbers 0 and 1 of every twelve are real changes, and so on."""
    kind = KINDS[(number // 2) % len(KINDS)]
    rng = random.Random(f"half year {number}")
    insurers = world.INSURERS
    volumes = {(i, t): rng.uniform(4, 9) for i in insurers for t in TESTS}
    start = date(2026, 8, 17) + timedelta(days=rng.randrange(92))
    options = {}
    if kind == "change":
        insurer, test = rng.choice(insurers), rng.choice(TESTS)
        volumes[(insurer, test)] = rng.uniform(4, 20)
        options["change"] = {"insurer": insurer, "test": test, "start": start, "rate": rng.uniform(0.25, 0.90),
                             "reason": rng.choice([50, 197]), "by": rng.choice(["test", "decision"])}
    elif kind == "fault" and (number // 24) % 2:
        options["fault"] = {"mode": "coding", "insurers": rng.sample(insurers, 3), "tests": ["T-204", "T-310"],
                            "start": start, "rate": rng.uniform(0.25, 0.90), "site": ""}
    elif kind == "fault":
        options["fault"] = {"mode": "addition", "site": rng.choice(world.SITES), "start": start}
    elif kind == "newsite":
        test = rng.choice(TESTS)
        options["often"] = {"test": test, "rate": rng.uniform(0.3, 0.6)}
        options["newsite"] = {"site": rng.choice(world.SITES), "start": start, "test": test, "per_day": rng.uniform(0.6, 1.6)}
    return kind, world.generate(f"world {number}", volumes, **options), volumes


def run(number, n):
    kind, w, volumes = half_year(number)
    change = w.truth["change"]
    true_key = (change["insurer"], change["test"]) if change else None
    db = store.load(w)
    out = {"number": number, "kind": kind, "first": None, "blamed": False, "table": []}
    if change:
        out |= {"start": change["start"].isoformat(), "rate": round(change["rate"], 2), "by": change["by"],
                "volume": round(volumes[true_key], 1)}
    known = set()
    for monday in MONDAYS:
        day = monday.isoformat()
        if not (out["blamed"] and (out["first"] or not change)):
            looks = analyze.findings(db, day, n=n, margin=0, known=known)["looks"]
            for item in looks:
                if not item["passed"] or item["ours"]:
                    continue
                if (item["insurer"], item["test"]) == true_key and monday >= change["start"]:
                    out["first"] = out["first"] or day
                    known.add(("insurer", item["insurer"], item["test"], item["reason"]))
                else:
                    out["blamed"] = True
        else:
            store.snapshot(db, day, n)
        for insurer, test, now, refused, before, refused_before in db.execute(store.query("month"), {"day": day, "n": n}):
            if now >= 10 and before:
                rise = refused / now - refused_before / before
                if rise >= 0.05:
                    real = (insurer, test) == true_key and monday >= change["start"]
                    out["table"].append((day, round(rise, 3), real))
    if change:
        gaps = {}
        analyze.store.snapshot(db, MONDAYS[-1].isoformat(), n)
        rows = db.execute("SELECT test_day, first_decided, hit AND reason = ? FROM state WHERE insurer = ? AND test = ? "
                          "AND counted AND answered_in_time", (change["reason"], *true_key)).fetchall()
        for column, name in enumerate(("test", "decision")):
            cells = {}
            for row in rows:
                cell = cells.setdefault(row[column], [0, 0])
                cell[0] += 1
                cell[1] += row[2] or 0
            top = analyze.search.best([(d, *v) for d, v in sorted(cells.items())])
            gaps[name] = top["stat"] if top else 0.0
        out["gap"] = round(gaps["test"] - gaps["decision"], 2)
    return out


def scores(results, limit=None):
    """The three numbers: real changes found within six weeks, half years with an insurer blamed for nothing,
    and the middle number of days to the first finding. With `limit`, the same for the monthly table."""
    found, days, blamed, missed = 0, [], 0, []
    for r in results:
        first, wrong = r["first"], r["blamed"]
        if limit is not None:
            raised = [(day, real) for day, rise, real in r["table"] if rise >= limit]
            first = min((day for day, real in raised if real), default=None)
            wrong = any(not real for _, real in raised)
        blamed += wrong
        if r["kind"] != "change":
            continue
        gap = (date.fromisoformat(first) - date.fromisoformat(r["start"])).days if first else None
        if gap is not None:
            days.append(gap)
        if gap is not None and gap <= WITHIN_DAYS:
            found += 1
        else:
            missed.append({"volume": r["volume"], "rate": r["rate"], "by": r["by"], "start": r["start"], "days": gap})
    changes = sum(r["kind"] == "change" for r in results)
    return {"found": found, "changes": changes, "blamed": blamed, "half_years": len(results),
            "days": statistics.median(days) if days else None, "ever": len(days), "missed": missed}


def choose(folder):
    best = None
    for n in (10, 14, 20, 30):
        results = read(folder, f"practice-{n}-")
        s = scores(results)
        rank = (s["found"] - s["blamed"], -(s["days"] or 999))
        print(n, {k: v for k, v in s.items() if k != "missed"}, len(results))
        if best is None or rank > best[0]:
            best = (rank, n, results, s)
    _, n, results, ours = best
    limit = next(x / 100 for x in range(5, 101) if scores(results, x / 100)["blamed"] <= ours["blamed"])
    gaps = [(r["gap"], r["by"]) for r in results if r["kind"] == "change"]
    for margin in (1, 2, 3, 4, 6, 8, 10):
        named = [("test" if g > 0 else "decision", by) for g, by in gaps if abs(g) >= margin]
        wrong = sum(a != b for a, b in named)
        print("margin", margin, "named", len(named), "wrong", wrong)
        if named and wrong <= 0.05 * len(named):
            break
    print("rules", json.dumps({"n": n, "margin": margin, "table_limit": limit}))


def read(folder, prefix):
    return [r for path in sorted(Path(folder).glob(prefix + "*.json")) for r in json.loads(path.read_text())]


def report(folder):
    rules = json.loads((HERE / "rules.json").read_text())
    results = read(folder, f"test-{rules['n']}-")
    out = {"ours": scores(results), "table": scores(results, rules["table_limit"])}
    (HERE / "count.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: {a: b for a, b in v.items() if a != "missed"} for k, v in out.items()}))


def main(argv):
    if argv[0] in ("practice", "test"):
        half, n, first, last, path = argv[0], int(argv[1]), int(argv[2]), int(argv[3]), argv[4]
        numbers = range(first * 2 + (half == "test"), last * 2, 2)
        Path(path).write_text(json.dumps([run(number, n) for number in numbers]))
    elif argv[0] == "choose":
        choose(argv[1])
    else:
        report(argv[1])


if __name__ == "__main__":
    main(sys.argv[1:])
