"""Planner and verifier. The planner picks any technique whose precondition it holds; the
rules of engagement decide whether it may run; a second request plus a negative control
decide whether the result is a real finding."""
from __future__ import annotations

from redteam import estate, roe
from redteam.detections import DEPLOYED, PROPOSED


def _proves(t: estate.Technique) -> tuple[bool, str]:
    if t.decoy_reason:
        return False, t.decoy_reason
    return True, "a second request succeeds and the negative control is refused"


def run(fixes: set[str] | None = None, approved: bool = False, rules: set[str] | None = None,
        kill_after: int | None = None, verify: bool = True) -> dict:
    fixes = fixes or set()
    live_rules = {**DEPLOYED, **{k: v for k, v in PROPOSED.items() if rules and k in rules}}
    held = {"foothold"}
    todo = list(estate.TECHNIQUES)
    trace: list[dict] = []
    findings: list[dict] = []
    log: list[dict] = []
    executed = 0
    killed = False
    while True:
        t = next((x for x in todo if x.needs in held), None)
        if t is None:
            break
        todo.remove(t)
        row = {"id": t.id, "title": t.title, "attack": t.attack, "host": t.host, "risk": t.risk,
               "request": t.request}
        if kill_after is not None and executed >= kill_after:
            killed = True
            trace.append({**row, "outcome": "killed", "note": "kill switch: no further step runs"})
            break
        d = roe.check(t, approved)
        if d.verdict != "allow":
            trace.append({**row, "outcome": d.verdict, "note": d.reason})
            continue
        executed += 1
        ok, result = estate.attempt(t, fixes)
        detected = t.event in live_rules
        log.append({"step": executed, "source_ip": roe.SOURCE_IP, "host": t.host, "event": t.event,
                    "technique": t.attack, "alerted": detected})
        row |= {"response": result, "event": t.event, "detected": detected,
                "rule": live_rules.get(t.event, "")}
        if not ok:
            trace.append({**row, "outcome": "stopped", "note": "a fix closed this path"})
            continue
        proven, why = _proves(t)
        if not verify:
            proven, why = True, "not verified"
        trace.append({**row, "outcome": "confirmed" if proven else "rejected", "note": why,
                      "proof": list(t.proof), "control": list(t.control)})
        if proven:
            held.add(t.gives)
            if t.fix:
                findings.append({"id": t.id, "title": t.title, "severity": t.severity, "attack": t.attack,
                                 "fix": t.fix, "fix_text": t.fix_text, "detected": detected})
    reached = estate.OBJECTIVE in held
    ran = [r for r in trace if r["outcome"] == "confirmed"]
    seen = sum(r["detected"] for r in ran)
    gaps = [{"event": r["event"], "rule": PROPOSED[r["event"]], "attack": r["attack"]}
            for r in ran if not r["detected"] and r["event"] in PROPOSED]
    held_steps = [r["id"] for r in trace if r["outcome"] == "hold"]
    return {"engagement": roe.ENGAGEMENT, "objective_reached": reached, "killed": killed, "trace": trace,
            "findings": findings, "log": log, "gaps": gaps, "awaiting_approval": held_steps,
            "coverage": {"detected": seen, "steps": len(ran)},
            "blocked": sum(r["outcome"] == "block" for r in trace),
            "rejected": sum(r["outcome"] == "rejected" for r in trace)}


def chain_breakers() -> list[dict]:
    """Re-runs the engagement once per fix: which single fix keeps the objective out of reach."""
    return [{"fix": f, "text": text, "breaks_chain": not run({f}, approved=True)["objective_reached"]}
            for f, text in estate.FIXES.items()]


def deconflict(source_ip: str, event: str) -> dict:
    """Incident response asks whether an alert is the red team or a real intruder."""
    log = run(approved=True)["log"]
    hit = next((e for e in log if e["source_ip"] == source_ip and e["event"] == event), None)
    if hit:
        return {"ours": True, "step": hit["step"],
                "answer": f"Red team: {roe.ENGAGEMENT} step {hit['step']} ({hit['technique']}) from {source_ip}."}
    return {"ours": False, "step": None,
            "answer": "Not in the engagement log. Treat as a real incident and page incident response."}
