"""Reads a pod plan from tables and refuses, in plain words, one that cannot be scheduled."""
import csv
import io
import math
import re
from datetime import date, timedelta
from functools import lru_cache

LIMITS = {"implementations": 6, "people": 20, "feeds": 30, "tasks": 80}
COLUMNS = {
    "implementations": ["id", "name", "promised", "sow_hours", "spent_hours"],
    "people": ["id", "name", "skills", "hours_per_day", "off"],
    "feeds": ["id", "implementation", "name", "required", "state", "expected"],
    "tasks": ["id", "implementation", "name", "skill", "person", "hours", "after", "feed", "from_spec", "real_data"],
}
TITLES = {"implementations": "Implementations", "people": "People", "feeds": "Partner files", "tasks": "Tasks"}


class PlanError(ValueError):
    pass


def _rows(table, text):
    try:
        lines = [x for x in csv.reader(io.StringIO(text.strip().lstrip("\ufeff"))) if any(c.strip() for c in x)]
    except csv.Error:
        raise PlanError(f"{TITLES[table]}: this is not readable as comma-separated text.") from None
    if not lines:
        raise PlanError(f"{TITLES[table]}: the table is empty. Keep the line with the column names.")
    head = [c.strip().lower() for c in lines[0]]
    missing = [c for c in COLUMNS[table] if c not in head]
    if missing:
        raise PlanError(f"{TITLES[table]}: the first line needs the column {', '.join(missing)}.")
    out = []
    for n, cells in enumerate(lines[1:], 2):
        if len(cells) != len(head):
            raise PlanError(f"{TITLES[table]}, line {n}: {len(cells)} values for {len(head)} columns.")
        out.append(dict(zip(head, (c.strip() for c in cells))))
    return out


def _day(value, where, what):
    try:
        d = date.fromisoformat(str(value).strip())
    except ValueError:
        raise PlanError(f"{where}: {what} must be a date like 2027-03-08, not \"{str(value)[:30]}\".") from None
    if not 2020 <= d.year <= 2090:
        raise PlanError(f"{where}: {what} is outside 2020 to 2090.")
    return d


def _number(value, where, what, low, high):
    try:
        x = float(value)
    except (TypeError, ValueError):
        x = math.nan
    if not low <= x <= high:
        raise PlanError(f"{where}: {what} must be a number from {low} to {high}, not \"{str(value)[:30]}\".")
    return int(x) if x == int(x) else round(x, 2)


def _yes(value, where, what):
    word = str(value).strip().lower()
    if word in ("yes", "true", "y"):
        return True
    if word in ("no", "false", "n", ""):
        return False
    raise PlanError(f"{where}: {what} must be yes or no.")


def _list(value):
    items = value if isinstance(value, list) else str(value or "").split(";")
    return list(dict.fromkeys(str(x).strip() for x in items if str(x).strip()))


def _ranges(value, where):
    out = []
    for part in _list(value):
        first, _, last = part.partition("..")
        a = _day(first, where, "off")
        b = _day(last or first, where, "off")
        if b < a or (b - a).days > 400:
            raise PlanError(f"{where}: the time off {part[:40]} runs backwards or is longer than 400 days.")
        out.append(f"{a}..{b}")
    return out


def build_plan(raw):
    """Turn raw rows (from JSON or CSV) into a checked plan. Raises PlanError."""
    if not isinstance(raw, dict):
        raise PlanError("There is no plan in this request.")
    for table, most in LIMITS.items():
        rows = raw.get(table)
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise PlanError(f"{TITLES[table]}: this table is missing.")
        if len(rows) > most:
            raise PlanError(f"{TITLES[table]}: {len(rows)} lines, this app plans at most {most}.")
        seen = set()
        for n, r in enumerate(rows, 2):
            key = str(r.get("id", "")).strip()
            if not re.fullmatch(r"[\w.-]{1,40}", key):
                raise PlanError(f"{TITLES[table]}, line {n}: the id must be letters, digits, dots or hyphens.")
            if key in seen:
                raise PlanError(f"{TITLES[table]}, line {n}: the id {key} is used twice.")
            seen.add(key)
            if not 1 <= len(str(r.get("name", "")).strip()) <= 80:
                raise PlanError(f"{TITLES[table]}, line {n}: the name must have 1 to 80 letters.")
    if not raw["tasks"]:
        raise PlanError("Tasks: the plan needs at least one task.")

    today = _day(raw.get("today"), "Plan", "today")
    plan = {"today": str(today), "holidays": [str(_day(h, "Plan", "a holiday")) for h in _list(raw.get("holidays"))]}

    plan["implementations"] = []
    for n, r in enumerate(raw["implementations"], 2):
        at = f"Implementations, line {n}"
        promised = _day(r.get("promised"), at, "promised")
        if not 0 <= (promised - today).days <= 730:
            raise PlanError(f"{at}: the promised go-live must be within two years from {today}.")
        plan["implementations"].append({
            "id": str(r["id"]).strip(), "name": str(r["name"]).strip(), "promised": str(promised),
            "sow_hours": _number(r.get("sow_hours"), at, "sow_hours", 0, 100000),
            "spent_hours": _number(r.get("spent_hours"), at, "spent_hours", 0, 100000)})
    impls = {i["id"] for i in plan["implementations"]}

    plan["people"] = []
    for n, r in enumerate(raw["people"], 2):
        at = f"People, line {n}"
        plan["people"].append({
            "id": str(r["id"]).strip(), "name": str(r["name"]).strip(), "skills": _list(r.get("skills")),
            "hours_per_day": _number(r.get("hours_per_day"), at, "hours_per_day", 1, 12),
            "off": _ranges(r.get("off"), at)})
    people = {p["id"]: p for p in plan["people"]}

    plan["feeds"] = []
    for n, r in enumerate(raw["feeds"], 2):
        at = f"Partner files, line {n}"
        state = str(r.get("state", "")).strip().lower()
        if state not in ("accepted", "waiting", "rejected"):
            raise PlanError(f"{at}: state must be accepted, waiting or rejected.")
        if str(r.get("implementation", "")).strip() not in impls:
            raise PlanError(f"{at}: there is no implementation {str(r.get('implementation'))[:40]}.")
        expected = _day(r.get("expected"), at, "expected")
        if abs((expected - today).days) > 730:
            raise PlanError(f"{at}: the expected date is more than two years from {today}.")
        plan["feeds"].append({
            "id": str(r["id"]).strip(), "implementation": str(r["implementation"]).strip(),
            "name": str(r["name"]).strip(), "required": _yes(r.get("required"), at, "required"),
            "state": state, "expected": str(expected)})
    feeds = {f["id"]: f for f in plan["feeds"]}

    plan["tasks"] = []
    ids = {str(r["id"]).strip() for r in raw["tasks"]}
    for n, r in enumerate(raw["tasks"], 2):
        at = f"Tasks, line {n}"
        t = {"id": str(r["id"]).strip(), "implementation": str(r.get("implementation", "")).strip(),
             "name": str(r["name"]).strip(), "skill": str(r.get("skill", "")).strip(),
             "person": str(r.get("person", "")).strip(),
             "hours": _number(r.get("hours"), at, "hours", 0.5, 400),
             "after": _list(r.get("after")), "feed": str(r.get("feed") or "").strip() or None,
             "from_spec": _yes(r.get("from_spec"), at, "from_spec"),
             "real_data": _yes(r.get("real_data"), at, "real_data")}
        if t["implementation"] not in impls:
            raise PlanError(f"{at}: there is no implementation {t['implementation'][:40]}.")
        if t["person"] not in people:
            raise PlanError(f"{at}: there is no person {t['person'][:40]}.")
        if t["skill"] not in people[t["person"]]["skills"]:
            raise PlanError(f"{at}: {people[t['person']]['name']} does not have the skill {t['skill'][:40]}.")
        for a in t["after"]:
            if a not in ids:
                raise PlanError(f"{at}: it comes after {a[:40]}, and there is no such task.")
        if t["feed"] and t["feed"] not in feeds:
            raise PlanError(f"{at}: there is no partner file {t['feed'][:40]}.")
        if t["feed"] and feeds[t["feed"]]["implementation"] != t["implementation"]:
            raise PlanError(f"{at}: the partner file {t['feed']} belongs to another implementation.")
        plan["tasks"].append(t)
    without = impls - {t["implementation"] for t in plan["tasks"]}
    if without:
        raise PlanError(f"Tasks: the implementation {min(without)} has no task.")
    _no_circle(plan["tasks"])
    return plan


def _no_circle(tasks):
    left = {t["id"]: set(t["after"]) for t in tasks}
    while left:
        free = [k for k, after in left.items() if not after & left.keys()]
        if not free:
            raise PlanError(f"Tasks: {', '.join(sorted(left)[:6])} wait for each other in a circle.")
        for k in free:
            del left[k]


def plan_from_text(today, holidays, implementations, people, feeds, tasks):
    text = {"implementations": implementations, "people": people, "feeds": feeds, "tasks": tasks}
    return build_plan({"today": today, "holidays": holidays, **{k: _rows(k, v) for k, v in text.items()}})


def plan_to_text(plan):
    def cell(v):
        if isinstance(v, bool):
            return "yes" if v else "no"
        return ";".join(v) if isinstance(v, list) else "" if v is None else str(v)

    out = {"today": plan["today"], "holidays": ";".join(plan["holidays"])}
    for table, columns in COLUMNS.items():
        f = io.StringIO()
        w = csv.writer(f, lineterminator="\n")
        w.writerow(columns)
        w.writerows([cell(r[c]) for c in columns] for r in plan[table])
        out[table] = f.getvalue()
    return out


def workdays(plan):
    """Monday to Friday without the holidays, for three years from the plan's today."""
    return _workdays(plan["today"], tuple(plan["holidays"]))


@lru_cache(maxsize=64)
def _workdays(today, holidays):
    first = date.fromisoformat(today)
    days = (first + timedelta(n) for n in range(366 * 3))
    return tuple(d for d in days if d.weekday() < 5 and str(d) not in holidays)
