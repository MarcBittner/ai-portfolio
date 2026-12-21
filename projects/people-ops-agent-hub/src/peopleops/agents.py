"""The four People agents. Each returns structured output; code, not the model, owns the decision rules."""

from __future__ import annotations

import json
from datetime import date, timedelta

from . import data, llm, store

CAND = {c["id"]: c for c in data.CANDIDATES}
THRESHOLD = 70
VERSIONS = ("screen-v1", "screen-v2")


def _d(s: str) -> date:
    return date.fromisoformat(s)


def screen(cid: str, version: str = "screen-v2") -> dict:
    c, r = CAND[cid], data.ROLE
    must = sum(s in c["skills"] for s in r["must"]) / len(r["must"])
    nice = sum(s in c["skills"] for s in r["nice"]) / len(r["nice"])
    if version == "screen-v1":
        parts = {"must_have_skills": 60 * must, "nice_to_have": 20 * nice, "years": 20 * min(c["years"] / (r["min_years"] * 3), 1)}
    else:
        parts = {"must_have_skills": 45 * must, "nice_to_have": 10 * nice, "years": 10 * min(c["years"] / (r["min_years"] * 2), 1),
                 "outcomes_stated": 25 if c["verified"] else 0, "people_tech": 10 * min(c["people_tech_years"] / 2, 1)}
    score = round(sum(parts.values()))
    flags = [f"missing: {s}" for s in r["must"] if s not in c["skills"]]
    if version == "screen-v2" and not c["verified"]:
        flags.append("no measurable outcome stated: validate the profile")
    return {"candidate": cid, "version": version, "score": score, "advance": score >= THRESHOLD,
            "breakdown": {k: round(v, 1) for k, v in parts.items()}, "flags": flags}


SCHEMA = "Reply with one JSON object only: {\"score\": integer 0-100, \"skills_seen\": [strings from the CV], \"reason\": string}."


def validate_model_screen(c: dict, raw: str) -> dict:
    """Structured-output check: shape, range, and every claimed skill must be on the CV."""
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < start:
        raise ValueError("reply is not a JSON object")
    obj = json.loads(raw[start:end + 1])
    score = obj.get("score")
    if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 100:
        raise ValueError("score must be an integer 0-100")
    seen = obj.get("skills_seen")
    if not isinstance(seen, list) or not all(isinstance(s, str) for s in seen):
        raise ValueError("skills_seen must be a list of strings")
    invented = [s for s in seen if s.lower() not in c["skills"]]
    if invented:
        raise ValueError(f"skills not on the CV: {', '.join(invented)}")
    return {"score": score, "skills_seen": seen, "reason": str(obj.get("reason", ""))[:300]}


def screen_with_model(cid: str, visitor: str = "") -> dict:
    base = screen(cid)
    c = CAND[cid]
    out = {**base, "model": None}
    if not llm.configured():
        out["model"] = {"used": False, "note": "no model gateway configured; rule-based answer shown"}
        return out
    prompt = f"Role: {data.ROLE['title']}, must have {', '.join(data.ROLE['must'])}. CV skills: {', '.join(c['skills'])}; {c['years']} years; outcomes stated: {c['verified']}.\n{SCHEMA}"
    try:
        got = llm.chat("You screen CVs for a People team.", prompt, visitor, max_tokens=160)
        parsed = validate_model_screen(c, got["text"])
    except (llm.GatewayUnavailable, ValueError, json.JSONDecodeError) as exc:
        out["model"] = {"used": False, "note": f"model answer rejected or unavailable ({exc}); rule-based answer shown"}
        return out
    out["model"] = {"used": True, "tier": got["tier"], "label": got["label"], "score": parsed["score"],
                    "reason": parsed["reason"], "gap_to_rules": parsed["score"] - base["score"]}
    return out


def _group(emp: dict) -> list[dict]:
    return [e for e in store.employees if e["skill_group"] == emp["skill_group"]]


def _out_on(emp_id: str, day: date) -> bool:
    return any(a["employee"] == emp_id and _d(a["from"]) <= day <= _d(a["to"]) for a in store.absences)


def _new_hire(e: dict, day: date) -> bool:
    return (day - _d(e["start"])).days < 30


def time_off(emp_id: str, start: str, end: str) -> dict:
    emp = next((e for e in store.employees if e["id"] == emp_id), None)
    if emp is None or _d(end) < _d(start):
        raise ValueError("unknown employee or end before start")
    days = [_d(start) + timedelta(n) for n in range((_d(end) - _d(start)).days + 1)]
    gaps, cover = [], {}
    for day in days:
        able = [e for e in _group(emp) if e["id"] != emp_id and not _out_on(e["id"], day) and not _new_hire(e, day)]
        cover[day.isoformat()] = [e["name"] for e in able]
        if not able:
            gaps.append(day.isoformat())
    if gaps:
        decision, why = "escalate", f"nobody in {emp['skill_group']} can cover {', '.join(gaps)}"
    else:
        decision, why = "approve", "every day has at least one experienced teammate on shift"
    res = {"employee": emp["name"], "from": start, "to": end, "decision": decision, "why": why, "coverage": cover, "gap_days": gaps}
    if decision == "approve":
        store.absences.append({"employee": emp_id, "from": start, "to": end, "kind": "vacation", "reason": "requested"})
        store.send("slack", emp["name"], f"Time off {start} to {end} approved; cover: {', '.join(sorted({n for v in cover.values() for n in v}))}", "time_off")
        store.log("time-off-agent", "approved", f"{emp['name']} {start}..{end}")
    else:
        store.send("slack", "people-team", f"{emp['name']} asked for {start} to {end}: {why}. Needs a human decision.", "time_off")
        store.log("time-off-agent", "escalated", f"{emp['name']} {start}..{end}")
    return res


def onboarding_reminders(emp_id: str, today: str = data.TODAY) -> dict:
    plan = store.onboarding.get(emp_id)
    emp = next((e for e in store.employees if e["id"] == emp_id), None)
    if not plan or not emp:
        raise ValueError("no onboarding plan for that employee")
    due, upcoming = [], []
    for task, off in plan["day_offsets"].items():
        when = _d(emp["start"]) + timedelta(off)
        if task in plan["done"]:
            continue
        (due if when <= _d(today) else upcoming).append({"task": task, "due": when.isoformat(), "days_late": (_d(today) - when).days})
    sent = []
    for t in due:
        sent.append(store.send("gmail" if t["task"] != "buddy_intro" else "slack", emp["name"], f"Reminder: {t['task'].replace('_', ' ')} (due {t['due']})", "onboarding"))
        plan["done"].append(t["task"])
    store.log("onboarding-agent", "reminders", f"{emp['name']}: {len(sent)} sent")
    return {"employee": emp["name"], "today": today, "sent": sent, "upcoming": upcoming}


def record_issues(today: str = data.TODAY) -> list[dict]:
    issues = []
    t = _d(today)
    for e in store.employees:
        age = (t - _d(e["record_updated"])).days
        if age > 90:
            issues.append({"employee": e["id"], "name": e["name"], "kind": "outdated", "detail": f"not updated for {age} days", "fix": "ask the manager to confirm the record, then stamp it"})
        if e["manager"] is None and e["team"] != "Leadership":
            issues.append({"employee": e["id"], "name": e["name"], "kind": "incomplete", "detail": "no manager on record", "fix": "assign a manager so permissions and approvals route"})
        if e["academy_course"] == "not_started" and (t - _d(e["start"])).days > 7:
            issues.append({"employee": e["id"], "name": e["name"], "kind": "mismatch", "detail": "hired and active, onboarding course not started", "fix": "enrol in the academy and remind the buddy"})
        if e["performance_rating"] is None and (t - _d(e["start"])).days > 180:
            issues.append({"employee": e["id"], "name": e["name"], "kind": "incomplete", "detail": "no performance rating after 6 months", "fix": "open the review cycle for this person"})
    return issues


def offer_accepted(event_id: str, candidate_id: str) -> dict:
    """Webhook handler: one event moves a person from hiring to onboarding, once."""
    if event_id in store.seen_events:
        return {"duplicate": True, "steps": []}
    c = CAND.get(candidate_id)
    if c is None or c["decision"] != "hired":
        raise ValueError("no accepted offer for that candidate")
    store.seen_events.add(event_id)
    eid = "e" + str(10 + len(store.employees))
    store.employees.append({"id": eid, "name": c["name"], "team": "Engineering", "manager": "e09", "skill_group": "backend", "start": data.TODAY,
                            "record_updated": data.TODAY, "performance_rating": None, "academy_course": "not_started"})
    store.onboarding[eid] = {"day_offsets": dict(data.ONBOARDING["e07"]["day_offsets"]), "done": []}
    steps = [
        {"platform": "hiring platform", "action": f"mark {c['name']} as hired"},
        {"platform": "people record", "action": f"create employee {eid}, manager e09"},
        {"platform": "academy", "action": "enrol in the onboarding course"},
        {"platform": "calendar", "action": "book day-1 welcome and week-1 check-in"},
        {"platform": "slack", "action": "invite to team channel, introduce buddy"},
    ]
    for s in steps:
        store.send(s["platform"], c["name"], s["action"], "handoff")
    first = onboarding_reminders(eid, data.TODAY)
    store.log("handoff-agent", "offer_accepted", f"{c['name']} -> {eid}")
    return {"duplicate": False, "employee": eid, "steps": steps, "first_reminders": len(first["sent"])}
