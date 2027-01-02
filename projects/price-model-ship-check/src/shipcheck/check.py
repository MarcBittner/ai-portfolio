"""The release rule. The SQL sums the misses by seller; this file turns them into one word per kind."""

import math
import sqlite3
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).parent
DB = HERE / "data" / "results.sqlite"

TOLERANCE = 0.5  # points of the paid price that a kind may get worse
Z = NormalDist().inv_cdf(0.975)
# Eight chances to find a bad row, so a single row needs more to be called worse.
Z_EIGHT = NormalDist().inv_cdf(1 - 0.025 / 8)

KINDS = ["small car", "family car", "small SUV", "large SUV", "pickup", "diesel pickup", "van", "electric car"]
PLURALS = dict(zip(KINDS, ["small cars", "family cars", "small SUVs", "large SUVs", "pickups", "diesel pickups",
                           "vans", "electric cars"], strict=True))
VERSIONS = {"1": "c1", "2": "c2", "3": "c3"}


def connect(path=DB):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def query(name):
    return (HERE / "queries" / f"{name}.sql").read_text() + (HERE / "queries" / "stats.sql").read_text()


def more_cars_needed(difference, error, cars):
    """How many more cars would settle an open row, if the gap stayed as it is."""
    totals = []
    if difference < TOLERANCE:
        totals.append(cars * (Z * error / (TOLERANCE - difference)) ** 2)
    if difference > 0:
        totals.append(cars * (Z_EIGHT * error / difference) ** 2)
    return max(1, math.ceil(min(totals) - cars))


def decide_row(difference, error, cars):
    low, high = difference - Z * error, difference + Z * error
    more = None
    if high < TOLERANCE:
        word = "no worse"
    elif difference - Z_EIGHT * error > 0:
        word = "worse"
    else:
        word, more = "too few to tell", more_cars_needed(difference, error, cars)
    return {"word": word, "more": more, "low": low, "high": high}


def decide_release(overall, rows):
    """overall and each row are (difference, error, cars). Ship needs a better average and eight 'no worse'."""
    difference, error, _ = overall
    better = difference + Z * error < 0
    words = [decide_row(*row) for row in rows]
    return {"ship": better and all(w["word"] == "no worse" for w in words), "better": better, "rows": words}


def names(kinds):
    plural = [PLURALS[k] for k in kinds]
    return plural[0] if len(plural) == 1 else ", ".join(plural[:-1]) + " and " + plural[-1]


def sentence(decision, kinds):
    worse = [k for k, r in zip(kinds, decision["rows"], strict=True) if r["word"] == "worse"]
    open_ = [k for k, r in zip(kinds, decision["rows"], strict=True) if r["word"] == "too few to tell"]
    if decision["ship"]:
        return "Ship. It misses by less on average, and no kind of car got worse."
    average = "It misses by less on average" if decision["better"] else "On average it is no clear improvement"
    if worse:
        joint = "but" if decision["better"] else "and it misses"
        return f"Do not ship. {average}, {joint} by more on {names(worse)}."
    if open_:
        joint = "but" if decision["better"] else "and"
        return f"Do not ship yet. {average}, {joint} for {names(open_)} there are too few sales to tell."
    return f"Do not ship. {average}."


def judge(result_rows):
    found = {r["kind"]: r for r in result_rows}
    stats = {k: (r["difference"], math.sqrt(r["variance"]), r["cars"]) for k, r in found.items()}
    kinds = [k for k in KINDS if k in found]
    decision = decide_release(stats["all"], [stats[k] for k in kinds])
    rows = [
        {"kind": kind, "cars": found[kind]["cars"], "old": found[kind]["old_miss"], "new": found[kind]["new_miss"],
         "difference": found[kind]["difference"], **word}
        for kind, word in zip(kinds, decision["rows"], strict=True)
    ]
    overall = found["all"]
    return {
        "ship": decision["ship"], "better": decision["better"], "decision": sentence(decision, kinds), "rows": rows,
        "overall": {"cars": overall["cars"], "old": overall["old_miss"], "new": overall["new_miss"],
                    "difference": overall["difference"]},
    }


def check_test_cars(con, choice):
    return judge(con.execute(query("test_cars"), {"version": VERSIONS[choice]}).fetchall())


def practice_summary(con):
    """Runs the same rule on every practice release and counts against the answers written down before."""
    count = {"releases": 0, "bad": 0, "good": 0, "average_ships_bad": 0, "ships_bad": 0, "holds_good": 0}
    sql = query("practice_cars")
    for release in con.execute("SELECT release_no, bad FROM practice ORDER BY release_no").fetchall():
        result = judge(con.execute(sql, {"release": release["release_no"]}).fetchall())
        count["releases"] += 1
        if release["bad"]:
            count["bad"] += 1
            count["average_ships_bad"] += result["overall"]["difference"] < 0
            count["ships_bad"] += result["ship"]
        else:
            count["good"] += 1
            count["holds_good"] += not result["ship"]
    return count
