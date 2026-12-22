"""Score each team's platform against the standards and order the gaps into a 90 day plan."""

from .estate import parse_pipeline, parse_plan
from .standards import AREAS, STANDARDS, WEIGHT

MODES = ("required", "advisory", "off")
PHASES = ("Days 1 to 30", "Days 31 to 60", "Days 61 to 90")


def run_checks(inputs: dict, modes: dict) -> list[dict]:
    """One row per standard that applies to the given inputs ("plan", "pipeline", "ops")."""
    rows = []
    for s in STANDARDS:
        mode = modes.get(s.id, "required")
        data = inputs.get(s.source)
        if mode == "off" or data is None or not s.applies(data):
            continue
        gaps = [{"subject": subject, "evidence": evidence} for subject, evidence in s.check(data)]
        rows.append({"id": s.id, "area": s.area, "severity": s.severity, "title": s.title, "why": s.why,
                     "fix": s.fix, "effort": s.effort, "mode": mode, "gaps": gaps})
    return rows


def score(rows: list[dict], fixed: set = frozenset()) -> int:
    counted = [r for r in rows if r["mode"] == "required"]
    total = sum(WEIGHT[r["severity"]] for r in counted)
    met = sum(WEIGHT[r["severity"]] for r in counted if not r["gaps"] or (r["team"], r["id"]) in fixed)
    return round(100 * met / total) if total else 100


def plan(rows: list[dict], days_per_month: float) -> dict:
    """Critical first, then by severity and least effort, filled into three months of capacity."""
    open_rows = [r for r in rows if r["gaps"] and r["mode"] == "required"]
    open_rows.sort(key=lambda r: (-WEIGHT[r["severity"]], r["effort"] * len(r["gaps"]), r["id"], r["team"]))
    items, used, fixed = [], [0.0, 0.0, 0.0], set()
    phase = 0
    for r in open_rows:
        days = r["effort"] * len(r["gaps"])
        while phase < 3 and used[phase] + days > days_per_month:
            phase += 1
        if phase < 3:
            used[phase] += days
        items.append({"team": r["team"], "id": r["id"], "title": r["title"], "severity": r["severity"],
                      "days": days, "phase": phase})
    phases = []
    for n, name in enumerate(PHASES):
        fixed |= {(i["team"], i["id"]) for i in items if i["phase"] == n}
        phases.append({"name": name, "days": used[n], "score_after": score(rows, fixed),
                       "items": [i for i in items if i["phase"] == n]})
    return {"phases": phases, "later": [i for i in items if i["phase"] == 3]}


def review(teams: list[dict], modes: dict, days_per_month: float) -> dict:
    all_rows, cards = [], []
    for t in teams:
        inputs = {"plan": parse_plan(t["plan"]), "pipeline": parse_pipeline(t["pipeline"]), "ops": t["ops"]}
        rows = [dict(r, team=t["name"]) for r in run_checks(inputs, modes)]
        all_rows.extend(rows)
        areas = {}
        for area in AREAS:
            mine = [r for r in rows if r["area"] == area]
            gaps = sum(len(r["gaps"]) for r in mine if r["mode"] == "required")
            worst = max((r["severity"] for r in mine if r["gaps"] and r["mode"] == "required"),
                        key=WEIGHT.get, default=None)
            areas[area] = {"gaps": gaps, "worst": worst, "checked": bool(mine)}
        cards.append({"name": t["name"], "what": t["what"], "monthly_cost": t["ops"]["monthly_cost"],
                      "score": score(rows), "areas": areas, "rows": rows})
    return {"score": score(all_rows), "areas": AREAS, "teams": cards,
            "open_gaps": sum(len(r["gaps"]) for r in all_rows if r["mode"] == "required"),
            "critical": sum(len(r["gaps"]) for r in all_rows
                            if r["mode"] == "required" and r["severity"] == "critical"),
            "plan": plan(all_rows, days_per_month)}


def gate(kind: str, text: str, modes: dict) -> dict:
    """The same standards applied to one proposed change. Required critical or high gaps block it."""
    data = parse_plan(text) if kind == "plan" else parse_pipeline(text)
    rows = run_checks({kind: data}, modes)
    missed = [r for r in rows if r["gaps"]]
    blocking = [r for r in missed if r["mode"] == "required" and r["severity"] in ("critical", "high")]
    return {"blocked": bool(blocking), "checked": len(rows), "blocking": blocking,
            "warnings": [r for r in missed if r not in blocking]}
