"""Scope gaps, cross-modality investigation, outcome rules and risk ranking. Every finding comes from a query."""
import math

from .db import CANDIDATE, PREVIOUS, VEHICLE_LATENCY_MS

LABEL = {"simulation": "Simulation", "closed_course": "Closed course", "on_road": "On road"}
LATENCY_TOLERANCE_MS = 20
MITIGATIONS = {
    "restrict_odd": "Remove this condition from the operating domain",
    "software_fix": "Fix in software before release",
    "rerun_test": "Rerun or rescore the test",
}


def wilson(passes: int, runs: int, z: float = 1.96) -> tuple[float, float]:
    p = passes / runs
    centre = p + z * z / (2 * runs)
    spread = z * math.sqrt(p * (1 - p) / runs + z * z / (4 * runs * runs))
    denom = 1 + z * z / runs
    return (centre - spread) / denom, (centre + spread) / denom


def _rows(con, sql: str, *args) -> list[dict]:
    return [dict(r) for r in con.execute(sql, args)]


def scenario(con, sid: str) -> dict:
    found = _rows(con, "SELECT s.*, c.name AS condition, c.lighting, c.weather, c.scope FROM scenario s "
                       "JOIN odd_condition c ON c.id = s.condition_id WHERE s.id = ?", sid)
    if not found:
        raise KeyError(sid)
    s = found[0]
    runs = _rows(con, "SELECT * FROM run WHERE scenario_id = ? AND build = ?", sid, CANDIDATE)
    results = []
    for plan in _rows(con, "SELECT modality, min_runs FROM plan WHERE scenario_id = ? ORDER BY rowid", sid):
        run = next((r for r in runs if r["modality"] == plan["modality"]), None)
        done = run["runs"] if run else 0
        rate = run["passes"] / run["runs"] if run else None
        results.append({
            "modality": plan["modality"], "label": LABEL[plan["modality"]], "min_runs": plan["min_runs"],
            "runs": done, "passes": run["passes"] if run else 0, "rate": rate,
            "verdict": "not run" if rate is None else ("pass" if rate >= s["pass_rate"] else "fail"),
        })
    s["results"] = results
    s["gaps"] = [f"{r['label']}: {r['runs']} of {r['min_runs']} planned runs" for r in results
                 if r["runs"] < r["min_runs"]]
    s["disagrees"] = len({r["verdict"] for r in results if r["verdict"] != "not run"}) > 1
    s["regressed"] = bool(_regressions(con, sid)[1])
    s["disposition"] = next(iter(_rows(con, "SELECT outcome, reason FROM disposition WHERE scenario_id = ?", sid)),
                            None)
    return s


def scenarios(con) -> list[dict]:
    return [scenario(con, r["id"]) for r in _rows(con, "SELECT id FROM scenario ORDER BY id")]


REGRESSION_SQL = """SELECT n.modality, o.passes * 1.0 / o.runs AS previous_rate, n.passes * 1.0 / n.runs AS candidate_rate
FROM run n JOIN run o ON o.scenario_id = n.scenario_id AND o.modality = n.modality AND o.build = ?
WHERE n.scenario_id = ? AND n.build = ?"""


def _regressions(con, sid: str) -> tuple[list[dict], list[str]]:
    rows = _rows(con, REGRESSION_SQL, PREVIOUS, sid, CANDIDATE)
    worse = [r["modality"] for r in rows if r["previous_rate"] - r["candidate_rate"] > 0.02]
    return rows, worse


SETUP_SQL = """SELECT modality, {column} FROM run WHERE scenario_id = ? AND build = ? ORDER BY rowid"""


def investigate(con, sid: str) -> dict:
    """Rule out test-setup causes first; only what survives is called software behaviour."""
    s = scenario(con, sid)
    steps, setup, unrepresentative = [], [], set()

    def step(question: str, sql: str, rows: list, ok: bool, finding: str):
        steps.append({"question": question, "sql": sql, "rows": rows, "ok": ok, "finding": finding})

    for column, question, name in (
        ("software_hash", "Did every test run the same software?", "software build"),
        ("map_version", "Did every test use the same map?", "map version"),
        ("criterion_version", "Was every test scored with the same pass rule?", "pass rule"),
    ):
        sql = SETUP_SQL.format(column=column)
        rows = _rows(con, sql, sid, CANDIDATE)
        values = sorted({r[column] for r in rows})
        same = len(values) == 1
        if not same:
            setup.append(name)
        step(question, sql, rows, same, f"Yes, all {values[0]}." if same else f"No: {' and '.join(values)}.")

    sql = SETUP_SQL.format(column="latency_ms")
    rows = _rows(con, sql, sid, CANDIDATE)
    off = [r for r in rows if abs(r["latency_ms"] - VEHICLE_LATENCY_MS) > LATENCY_TOLERANCE_MS]
    unrepresentative.update(r["modality"] for r in off)
    step("Does each test use the vehicle's measured actuation latency?", sql, rows, not off,
         f"Yes, within {LATENCY_TOLERANCE_MS} ms of {VEHICLE_LATENCY_MS} ms." if not off else
         f"No: {LABEL[off[0]['modality']].lower()} assumed {off[0]['latency_ms']} ms; "
         f"the vehicle measures {VEHICLE_LATENCY_MS} ms. Its result does not represent the car.")

    sql = "SELECT modality, passes, runs FROM run WHERE scenario_id = ? AND build = ? ORDER BY rowid"
    rows = _rows(con, sql, sid, CANDIDATE)
    bounds = {r["modality"]: wilson(r["passes"], r["runs"]) for r in rows}
    noise = not s["disagrees"] or max(lo for lo, _ in bounds.values()) <= min(hi for _, hi in bounds.values())
    step("Is the difference larger than sampling noise (95% Wilson intervals)?", sql,
         [{**r, "low": round(bounds[r["modality"]][0], 3), "high": round(bounds[r["modality"]][1], 3)} for r in rows],
         noise, "The modalities agree on the verdict." if not s["disagrees"] else
         ("No: the intervals overlap, so more runs are needed." if noise else "Yes: the intervals do not overlap."))

    rows, worse = _regressions(con, sid)
    step(f"Did this get worse since {PREVIOUS}?", REGRESSION_SQL, rows, not worse,
         f"Yes, on {', '.join(LABEL[m].lower() for m in worse)}." if worse else
         ("No." if rows else f"No {PREVIOUS} runs to compare."))

    representative = [r for r in s["results"] if r["verdict"] != "not run" and r["modality"] not in unrepresentative]
    failing = [r["label"].lower() for r in representative if r["verdict"] == "fail"]
    if setup:
        cause, suggested = f"Test setup differs ({', '.join(setup)}). Rerun before reporting.", "inconclusive"
    elif failing and unrepresentative:
        cause = f"Simulation setup is wrong. Report the physical result: {' and '.join(failing)} failed."
        suggested = "fail"
    elif failing:
        cause, suggested = f"Software behaviour: {' and '.join(failing)} below the required pass rate.", "fail"
    elif s["gaps"]:
        cause, suggested = "Results pass, but the planned scope was not met.", "inconclusive"
    else:
        cause, suggested = "All planned tests ran and passed.", "pass"
    return {"scenario": s, "steps": steps, "cause": cause, "suggested": suggested}


class Refused(ValueError):
    pass


def record(con, sid: str, outcome: str, reason: str) -> None:
    found = investigate(con, sid)
    s, reason = found["scenario"], reason.strip()
    if outcome not in ("pass", "fail", "inconclusive"):
        raise Refused("Outcome must be pass, fail or inconclusive.")
    if len(reason) < 15:
        raise Refused("Give a reason of at least 15 characters.")
    if outcome == "pass" and found["suggested"] != "pass":
        raise Refused(f"Cannot report a pass. {found['cause']}" +
                      (f" Scope gaps: {'; '.join(s['gaps'])}." if s["gaps"] else ""))
    con.execute("INSERT OR REPLACE INTO disposition VALUES (?,?,?)", (sid, outcome, reason))


def risks(con) -> list[dict]:
    mitigations = {r["scenario_id"]: r for r in _rows(con, "SELECT * FROM mitigation")}
    out = []
    for s in scenarios(con):
        outcome = s["disposition"]["outcome"] if s["disposition"] else None
        if outcome == "pass" or (outcome is None and not (s["disagrees"] or s["gaps"] or s["regressed"]
                                                        or any(r["verdict"] == "fail" for r in s["results"]))):
            continue
        score = s["severity"] * s["exposure"] * (2 if s["regressed"] else 1)
        out.append({
            "id": s["id"], "name": s["name"], "condition": s["condition"], "team": s["team"],
            "severity": s["severity"], "exposure": s["exposure"], "regressed": s["regressed"], "score": score,
            "priority": "P1" if score >= 15 else "P2" if score >= 9 else "P3",
            "outcome": outcome or "not reviewed",
            "why": s["disposition"]["reason"] if s["disposition"] else "; ".join(
                (["test types disagree"] if s["disagrees"] else []) + s["gaps"]),
            "mitigation": mitigations.get(s["id"]),
        })
    return sorted(out, key=lambda r: (-r["score"], r["id"]))


def mitigate(con, sid: str, action: str, note: str) -> None:
    if action not in MITIGATIONS:
        raise Refused("Choose a mitigation.")
    if sid not in {r["id"] for r in risks(con)}:
        raise Refused(f"{sid} is not an open risk.")
    con.execute("INSERT OR REPLACE INTO mitigation VALUES (?,?,?)", (sid, action, note.strip()))


def odd(con) -> list[dict]:
    open_risks = {r["id"]: r for r in risks(con)}
    out = []
    for s in scenarios(con):
        outcome = s["disposition"]["outcome"] if s["disposition"] else None
        risk = open_risks.get(s["id"])
        action = risk["mitigation"]["action"] if risk and risk["mitigation"] else None
        if outcome == "pass":
            status = "Keep in domain"
        elif action == "restrict_odd":
            status = "Restrict"
        elif outcome is None:
            status = "Not reviewed"
        else:
            status = "Hold"
        out.append({"condition": s["condition"], "lighting": s["lighting"], "weather": s["weather"],
                    "scope": s["scope"], "scenario": s["id"], "status": status})
    return out


def roadmap(con) -> list[dict]:
    return [{"team": r["team"], "ask": r["mitigation"]["note"] or r["name"], "scenario": r["id"],
             "priority": r["priority"]}
            for r in risks(con) if r["mitigation"] and r["mitigation"]["action"] == "software_fix"]
