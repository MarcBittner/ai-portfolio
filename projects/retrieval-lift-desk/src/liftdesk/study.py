"""Two studies on made-up logs, loaded into SQLite. The SQL shown on the page is the SQL that runs."""

import math
import random
import sqlite3
from functools import lru_cache

PEOPLE = 480
USAGE_TABLES = """CREATE TABLE staff(person_id INTEGER PRIMARY KEY, adopted INTEGER);
CREATE TABLE usage(person_id INTEGER, week INTEGER, tasks REAL);"""
AB_TABLE = "CREATE TABLE experiment(person_id INTEGER PRIMARY KEY, arm INTEGER, rate_before REAL, rate REAL)"
ADOPTION_SQL = """WITH per_person AS (
  SELECT s.adopted, u.person_id,
         AVG(CASE WHEN u.week <  :cut THEN u.tasks END) AS before,
         AVG(CASE WHEN u.week >= :cut THEN u.tasks END) AS after
  FROM usage u JOIN staff s USING (person_id)
  WHERE u.week <= :last
  GROUP BY s.adopted, u.person_id
)
SELECT adopted, COUNT(*) AS people,
       AVG(after) AS after, AVG(after * after) AS after_sq,
       AVG(after - before) AS change, AVG((after - before) * (after - before)) AS change_sq
FROM per_person GROUP BY adopted ORDER BY adopted"""
WEEKLY_SQL = """SELECT u.week, s.adopted, AVG(u.tasks) AS tasks
FROM usage u JOIN staff s USING (person_id) GROUP BY u.week, s.adopted ORDER BY u.week, s.adopted"""
AB_SQL = """SELECT arm, COUNT(*) AS people,
       AVG(rate) AS y, AVG(rate * rate) AS yy,
       AVG(rate_before) AS x, AVG(rate_before * rate_before) AS xx,
       AVG(rate * rate_before) AS xy
FROM experiment GROUP BY arm ORDER BY arm"""


def _db(script, table, rows):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(script)
    db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)
    return db


def _difference(one, zero, value, square):
    estimate = one[value] - zero[value]
    spread = sum(max(g[square] - g[value] ** 2, 0) / (g["people"] - 1) for g in (one, zero))
    half = 1.96 * math.sqrt(spread)
    return {"estimate": round(estimate, 2), "interval": [round(estimate - half, 2), round(estimate + half, 2)]}


@lru_cache(maxsize=64)
def adoption(effect, selection, drift):
    """Adopters chose the assistant themselves (switched on in week 7). `effect` is what is planted, in tasks a week."""
    rng = random.Random(11)
    staff, usage = [], []
    for person in range(PEOPLE):
        adopted = int(rng.random() < 0.4)
        base = 12 + selection * adopted + rng.gauss(0, 2)
        staff.append((person, adopted))
        for week in range(1, 13):
            tasks = base + 0.1 * week + drift * week * adopted + effect * adopted * (week >= 7) + rng.gauss(0, 1.5)
            usage.append((person, week, tasks))
    db = _db(USAGE_TABLES, "staff", staff)
    db.executemany("INSERT INTO usage VALUES (?,?,?)", usage)
    zero, one = db.execute(ADOPTION_SQL, {"cut": 7, "last": 12}).fetchall()
    early_zero, early_one = db.execute(ADOPTION_SQL, {"cut": 4, "last": 6}).fetchall()
    placebo = _difference(early_one, early_zero, "change", "change_sq")
    placebo["passes"] = placebo["interval"][0] <= 0 <= placebo["interval"][1]
    did = _difference(one, zero, "change", "change_sq")
    weekly = [dict(r) for r in db.execute(WEEKLY_SQL)]
    db.close()
    return {
        "planted": effect, "naive": _difference(one, zero, "after", "after_sq"), "did": did, "placebo": placebo,
        "claim": did if placebo["passes"] else None, "adopters": one["people"], "others": zero["people"], "rows": len(usage),
        "weekly": weekly, "sql": ADOPTION_SQL,
    }


@lru_cache(maxsize=64)
def ab_test(lift, lost):
    """Half the people get the new ranking. `lost` drops that share of them, the least successful first, as a broken logger might."""
    rng = random.Random(23)
    rows = []
    for person in range(4000):
        arm = int(rng.random() < 0.5)
        skill = rng.betavariate(6, 6)
        before = sum(rng.random() < skill for _ in range(20)) / 20
        rate = sum(rng.random() < min(max(skill + lift * arm, 0), 1) for _ in range(20)) / 20
        rows.append((person, arm, before, rate))
    treated = sorted((r for r in rows if r[1]), key=lambda r: r[3])
    gone = {r[0] for r in treated[: int(len(treated) * lost)]}
    db = _db(AB_TABLE, "experiment", [r for r in rows if r[0] not in gone])
    zero, one = [dict(r) for r in db.execute(AB_SQL)]
    db.close()

    total = zero["people"] + one["people"]
    chi = (one["people"] - zero["people"]) ** 2 / total
    p = math.erfc(math.sqrt(chi / 2))
    var_x = sum(g["people"] * (g["xx"] - g["x"] ** 2) for g in (zero, one)) / total
    theta = sum(g["people"] * (g["xy"] - g["x"] * g["y"]) for g in (zero, one)) / total / var_x
    mean_x = sum(g["people"] * g["x"] for g in (zero, one)) / total
    for g in (zero, one):
        g["adj"] = g["y"] - theta * (g["x"] - mean_x)
        g["adj_sq"] = g["adj"] ** 2 + (g["yy"] - g["y"] ** 2) - 2 * theta * (g["xy"] - g["x"] * g["y"]) + theta**2 * (g["xx"] - g["x"] ** 2)

    def compare(value, square):
        estimate = one[value] - zero[value]
        half = 1.96 * math.sqrt(sum((g[square] - g[value] ** 2) / (g["people"] - 1) for g in (zero, one)))
        return {"estimate": round(estimate, 4), "half_width": round(half, 4), "interval": [round(estimate - half, 4), round(estimate + half, 4)]}

    plain, cuped = compare("y", "yy"), compare("adj", "adj_sq")
    fails = p < 0.001
    if fails:
        decision = "blocked"
    elif cuped["interval"][0] > 0:
        decision = "ship"
    elif cuped["interval"][1] < 0:
        decision = "do not ship"
    else:
        decision = "not enough to tell"
    return {
        "old": zero["people"], "new": one["people"], "srm": {"p": float(f"{p:.2g}"), "fails": fails}, "plain": plain, "cuped": cuped,
        "smallest_detectable": round(cuped["half_width"] / 1.96 * 2.8, 4), "decision": decision, "sql": AB_SQL,
    }
