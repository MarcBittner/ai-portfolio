import math
import re

from ahwa.library import (
    AGENT_RUNS,
    BLAST,
    CLASSES,
    CONTROLS,
    ENGINEERS,
    HELD_OUT,
    HOURS_PER_ENGINEER,
    INITIATIVES,
    ITEMS,
    LABELLED,
    SCENARIOS,
)

HUMAN, DRAFTED, AUTO = "human", "drafted", "auto"
MODE_LABEL = {HUMAN: "people only", DRAFTED: "agent drafts, person reviews", AUTO: "agent merges, sampled review"}
SENS = {c: i for i, c in enumerate(CLASSES)}
RUNS_PER_DAY = 1.5
REVIEW_SHARE = 0.35
REWORK_SHARE = 0.5
AUTO_SAMPLE = 0.1
REVIEWER_AGENT_CUT = 0.7
AGENT_SHARE_LIMIT = 0.5


def _item(row) -> dict:
    i, ini, title, cls, blast, spec, cov, days, value = row
    return {"id": i, "initiative": ini, "title": title, "cls": cls, "blast": blast, "spec": spec, "cov": cov,
            "days": days, "value": value}


def items() -> list[dict]:
    return [_item(r) for r in ITEMS]


def choose_mode(it: dict, scn: frozenset[str]) -> tuple[str, str]:
    if it["spec"] < 0.5:
        return HUMAN, "the spec is too vague for an agent to check its own work"
    if it["cov"] < 0.4 and it["blast"] != "low":
        return HUMAN, "too little test coverage to catch a wrong agent change"
    if it["cls"] == "phi" and "phi_workspace" not in scn:
        return HUMAN, "PHI: no approved agent workspace yet"
    if "audit_freeze" in scn and it["blast"] == "high":
        return HUMAN, "audit window: no agent changes to high-blast items"
    if it["cls"] in ("public", "internal") and it["blast"] == "low" and it["spec"] >= 0.85 and it["cov"] >= 0.8:
        return AUTO, "low blast, clear spec, strong tests"
    return DRAFTED, "clear enough for an agent draft; a person must approve"


def cost(it: dict, mode: str, scn: frozenset[str]) -> dict:
    raw = it["days"] * 8
    if mode == HUMAN:
        return {"hours": float(raw), "review": 0.0, "rework": 0.0, "runs": 0}
    if mode == AUTO:
        h = raw * AUTO_SAMPLE
        return {"hours": round(h, 1), "review": round(h, 1), "rework": 0.0, "runs": math.ceil(it["days"] * RUNS_PER_DAY)}
    review = raw * REVIEW_SHARE
    rework = (1 - it["cov"]) * raw * REWORK_SHARE
    if "reviewer_agent" in scn and it["blast"] == "low":
        review *= REVIEWER_AGENT_CUT
    return {"hours": round(review + rework, 1), "review": round(review, 1), "rework": round(rework, 1),
            "runs": math.ceil(it["days"] * RUNS_PER_DAY)}


def controls(it: dict, mode: str, scn: frozenset[str]) -> list[dict]:
    out = []
    agent = mode in (DRAFTED, AUTO)
    soc = not (mode == AUTO and it["blast"] != "low")
    out.append({"control": "soc2", "ok": soc, "text": CONTROLS["soc2"],
                "why": "" if soc else "an agent-merged change above low blast has no independent approver"})
    if it["cls"] == "phi":
        ok = not agent or "phi_workspace" in scn
        out.append({"control": "hipaa", "ok": ok, "text": CONTROLS["hipaa"],
                    "why": "" if ok else "an agent would touch PHI outside an approved workspace"})
    if it["cls"] in ("npi", "phi"):
        ok = mode != AUTO
        out.append({"control": "nycrr", "ok": ok, "text": CONTROLS["nycrr"],
                    "why": "" if ok else "nonpublic data changed without per-change human approval"})
    if "audit_freeze" in scn and it["blast"] == "high" and agent:
        out.append({"control": "soc2", "ok": False, "text": "SOC 2 audit window freeze",
                    "why": "agent change to a high-blast item during the audit window"})
    return out


def plan(scn: frozenset[str] = frozenset(), extra: list[dict] | None = None, forced: dict[str, str] | None = None) -> dict:
    forced = forced or {}
    hours_cap = (ENGINEERS - ("lose_engineer" in scn)) * HOURS_PER_ENGINEER
    rows = []
    for it in sorted(items() + (extra or []), key=lambda x: -x["value"]):
        auto_mode, reason = choose_mode(it, scn)
        mode = forced.get(it["id"], auto_mode)
        if it["id"] in forced:
            reason = "forced for this walk-through" if mode != auto_mode else reason
        rows.append({**it, "mode": mode, "mode_label": MODE_LABEL[mode], "reason": reason,
                     "auto_mode": auto_mode, "cost": cost(it, mode, scn), "controls": controls(it, mode, scn)})
    used_h = used_r = 0.0
    bound = {"hours": 0, "runs": 0}
    for r in rows:
        fails = [c for c in r["controls"] if not c["ok"]]
        r["gate"] = "block" if fails else "pass"
        r["gate_why"] = "; ".join(c["why"] for c in fails)
        if fails:
            r["status"], r["why_not"] = "blocked", r["gate_why"]
            continue
        over_h = used_h + r["cost"]["hours"] > hours_cap
        over_r = used_r + r["cost"]["runs"] > AGENT_RUNS
        if over_h or over_r:
            which = "engineer hours" if over_h else "agent runs"
            bound["hours" if over_h else "runs"] += 1
            r["status"], r["why_not"] = "deferred", f"not enough {which} left"
            continue
        used_h += r["cost"]["hours"]
        used_r += r["cost"]["runs"]
        r["status"], r["why_not"] = "committed", ""
    done = [r for r in rows if r["status"] == "committed"]
    review_h = sum(r["cost"]["review"] for r in done)
    rework_h = sum(r["cost"]["rework"] for r in done)
    raw_h = sum(r["days"] * 8 for r in done)
    agent_done = [r for r in done if r["mode"] != HUMAN]
    saved = sum(r["days"] * 8 - r["cost"]["hours"] for r in agent_done)
    flags = coherence(rows, scn)
    bottleneck = "engineer hours" if bound["hours"] >= bound["runs"] and bound["hours"] else ("agent runs" if bound["runs"] else "none")
    return {
        "scenarios": sorted(scn), "items": rows, "blocked": any(r["status"] == "blocked" for r in rows),
        "hours": {"used": round(used_h, 1), "cap": hours_cap}, "runs": {"used": int(used_r), "cap": AGENT_RUNS},
        "committed": len(done), "deferred": sum(r["status"] == "deferred" for r in rows),
        "value": sum(r["value"] for r in done),
        "economics": {"human_equivalent_hours": float(raw_h), "agent_drafted_items": len(agent_done),
                      "review_hours": round(review_h, 1), "rework_hours": round(rework_h, 1),
                      "saved_hours": round(saved, 1)},
        "bottleneck": bottleneck, "flags": flags,
    }


def coherence(rows: list[dict], scn: frozenset[str]) -> list[dict]:
    reviewers = {"uw": 2, "claims": 2, "broker": 2, "evidence": 2}
    if "lose_engineer" in scn:
        reviewers["evidence"] = 1
    flags = []
    for ini, name in INITIATIVES.items():
        done = [r for r in rows if r["initiative"] == ini and r["status"] == "committed"]
        days = sum(r["days"] for r in done)
        if not days:
            continue
        share = sum(r["days"] for r in done if r["mode"] != HUMAN) / days
        if share > AGENT_SHARE_LIMIT and reviewers[ini] < 2:
            flags.append({"initiative": ini, "name": name, "agent_share": round(share, 2), "reviewers": reviewers[ini],
                          "text": f"{name}: {round(share * 100)}% of committed work is agent-drafted with {reviewers[ini]} reviewer"})
    return flags


def diff(a: dict, b: dict) -> dict:
    sa = {r["id"]: r["status"] for r in a["items"]}
    sb = {r["id"]: r["status"] for r in b["items"]}
    ma = {r["id"]: r["mode"] for r in a["items"]}
    mb = {r["id"]: r["mode"] for r in b["items"]}
    return {"newly_committed": [i for i in sb if sb[i] == "committed" and sa.get(i) != "committed"],
            "dropped": [i for i in sa if sa[i] == "committed" and sb.get(i) != "committed"],
            "mode_changed": [i for i in sb if i in ma and ma[i] != mb[i]],
            "newly_blocked": [i for i in sb if sb[i] == "blocked" and sa.get(i) != "blocked"]}


_KW = {
    "phi": r"medical|diagnos|patient|injur|treatment|hospital|health|clinical|prescription",
    "npi": r"social security|ssn|bank|tax id|applicant|claimant name|account number|date of birth",
    "internal": r"rating|premium|deductible|retention|signing key|identity provider|login|rules?\b|evidence|audit|soc ?2|access",
}
_INI = {
    "claims": r"claim|adjuster|reserve|loss|injur",
    "evidence": r"evidence|audit|soc ?2|access review|penetration|compliance|retention check",
    "uw": r"underwrit|rating|appetite|premium|deductible|submission|quote rule",
    "broker": r"broker|portal|quote|login|dashboard|welcome",
}
_HIGH = r"rating|premium|deductible|reserve|identity provider|signing key|login flow|retention"
_LOW = r"typo|footer|spinner|dark mode|email|copy|column|status|welcome|link"


def baseline(text: str) -> dict:
    t = text.lower()
    cls = next((c for c in ("phi", "npi", "internal") if re.search(_KW[c], t)), "public")
    hit = next((k for k, p in _INI.items() if re.search(p, t)), None)
    ini = hit or "broker"
    blast = "high" if re.search(_HIGH, t) else ("low" if re.search(_LOW, t) else "medium")
    return {"initiative": ini, "cls": cls, "blast": blast, "ini_hit": hit is not None}


_ANSWER = re.compile(
    r"initiative\s*[=:]\s*(uw|claims|broker|evidence)\b.*?class\s*[=:]\s*(public|internal|npi|phi)\b.*?blast\s*[=:]\s*(low|medium|high)\b",
    re.I | re.S)


def parse_answer(text: str) -> dict | None:
    m = _ANSWER.search(text)
    return {"initiative": m.group(1).lower(), "cls": m.group(2).lower(), "blast": m.group(3).lower()} if m else None


def merge_class(a: str, b: str) -> str:
    return a if SENS[a] >= SENS[b] else b


def merge_initiative(model: str, kw: dict) -> str:
    return kw["initiative"] if kw["ini_hit"] else model


def merge_blast(a: str, b: str) -> str:
    return a if BLAST.index(a) >= BLAST.index(b) else b


def intake_item(value: int, rec: dict, rid: str = "N1") -> dict:
    return {"id": rid, "initiative": rec["initiative"], "title": "Incoming request", "cls": rec["cls"],
            "blast": rec["blast"], "spec": 0.7, "cov": 0.6, "days": 4, "value": value}


def evalset() -> dict:
    def score(rows):
        out = {"n": len(rows)}
        for k, idx in (("initiative", "initiative"), ("cls", "cls"), ("blast", "blast")):
            out[k] = sum(baseline(t)[idx] == (ini, c, b)[("initiative", "cls", "blast").index(idx)] for t, ini, c, b in rows)
        per, under = {}, 0
        for c in CLASSES:
            sub = [r for r in rows if r[2] == c]
            per[c] = f"{sum(baseline(t)['cls'] == c for t, _, _, _ in sub)}/{len(sub)}"
        for t, _, c, _ in rows:
            if SENS[baseline(t)["cls"]] < SENS[c]:
                under += 1
        return out | {"per_class": per, "under_classified": under}
    return {"tuned_on": score(LABELLED), "held_out": score(HELD_OUT)}


def selftest() -> list[dict]:
    base = plan()
    phi = plan(frozenset({"phi_workspace"}))
    byid = lambda p: {r["id"]: r for r in p["items"]}  # noqa: E731
    cases = [
        ("PHI items are people-only without the workspace",
         all(byid(base)[i]["mode"] == HUMAN for i in ("W4", "W12", "W14"))),
        ("approving the workspace moves PHI items to agent drafts", all(byid(phi)[i]["mode"] == DRAFTED for i in ("W4", "W12", "W14"))),
        ("a vague spec stays with people even with the workspace", byid(phi)["W5"]["mode"] == HUMAN),
        ("only low-blast, clear, well-tested public/internal items run without per-change review",
         {r["id"] for r in base["items"] if r["mode"] == AUTO} == {"W3", "W7", "W10"}),
        ("hours committed never exceed the cap", all(p["hours"]["used"] <= p["hours"]["cap"] for p in (base, phi, plan(frozenset({"lose_engineer"}))))),
        ("agent runs never exceed the cap", all(p["runs"]["used"] <= p["runs"]["cap"] for p in (base, phi))),
        ("forcing an agent onto PHI without the workspace is blocked", plan(forced={"W4": DRAFTED})["blocked"]),
        ("forcing agent-merge on a high-blast item is blocked", plan(forced={"W2": AUTO})["blocked"]),
        ("the audit freeze takes agents off high-blast items", all(byid(plan(frozenset({"audit_freeze"})))[i]["mode"] == HUMAN for i in ("W2", "W9"))),
        ("losing an engineer cuts the hour cap", plan(frozenset({"lose_engineer"}))["hours"]["cap"] == (ENGINEERS - 1) * HOURS_PER_ENGINEER),
        ("losing an engineer raises a single-reviewer flag", bool(plan(frozenset({"lose_engineer"}))["flags"])),
        ("a blocked item is never counted as committed", all(r["status"] != "committed" for p in (plan(forced={"W4": DRAFTED}),) for r in p["items"] if r["gate"] == "block")),
        ("every scenario name is known", set(SCENARIOS) == {"phi_workspace", "lose_engineer", "reviewer_agent", "audit_freeze"}),
        ("blast and class vocabularies are the ones the rules use", set(BLAST) == {"low", "medium", "high"} and CLASSES[-1] == "phi"),
    ]
    return [{"case": c, "ok": bool(ok)} for c, ok in cases]
