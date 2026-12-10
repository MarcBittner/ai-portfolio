import re
from math import floor

from cisd.data import (
    CAPACITY,
    CLASSES,
    COST,
    DOMAINS,
    DR,
    HOLDOUT,
    INCIDENTS,
    INITIATIVES,
    ONCALL,
    SLO_WINDOW_DAYS,
    SLOS,
    TEAM_WEEKS,
)

KEYWORDS = {
    "recovery": r"restor|failover|standby|backup|snapshot",
    "toil": r"manually|by hand for|woken to|rotate the same|again by hand",
    "detection": r"no alert|alert fired|customer (told|reported)|noticed|no alarm|muted",
    "rollout": r"in one step|all regions together|every region together|rolled back|apply changed|whole fleet",
    "isolation": r"every cell|all regions at once|every other tenant|shared (scheduler|proxy)",
    "capacity": r"filled|limit|ran out|exhaust|saturat|out of space|capacity",
}


def baseline(text: str) -> str | None:
    """Keyword rules. Used when no model answers, and as the second reader when one does."""
    scores = {c: len(re.findall(p, text.lower())) for c, p in KEYWORDS.items()}
    best = max(scores.values())
    return next((c for c in KEYWORDS if scores[c] == best), None) if best else None


def parse_label(reply: str) -> str | None:
    """A reply counts only if it names exactly one known class; anything else is no answer."""
    found = {c for c in CLASSES if re.search(rf"\b{c}\b", reply.lower())}
    return found.pop() if len(found) == 1 else None


def resolve(model: str | None, rules: str | None, human: str | None = None) -> dict:
    if human:
        return {"label": human, "status": "set by reviewer"}
    if model and model == rules:
        return {"label": model, "status": "model and rules agree"}
    if model and rules:
        return {"label": None, "status": f"needs a person: model says {model}, rules say {rules}"}
    if rules:
        return {"label": rules, "status": "rules only"}
    return {"label": None, "status": "needs a person: not enough in the writeup"}


def weeks_left(c: dict) -> int:
    return floor((c["limit"] - c["used"]) / c["weekly_growth"])


def slos() -> list[dict]:
    out = []
    for s in SLOS:
        budget = (100 - s["target"]) / 100 * SLO_WINDOW_DAYS * 24 * 60
        bad = s["other_bad_min"] + sum(i["minutes"] for i in INCIDENTS if i["slo"] == s["id"])
        out.append(s | {"budget_min": round(budget), "bad_min": bad, "burn_pct": round(100 * bad / budget)})
    return out


def risks() -> list[dict]:
    out = []
    for s in slos():
        out.append({"id": s["id"], "domain": s["domain"], "critical": s["burn_pct"] >= 100,
                    "text": f"{s['service']}: {s['target']}% SLO, {s['burn_pct']}% of the error budget used"})
    for c in CAPACITY:
        left = weeks_left(c)
        out.append({"id": c["id"], "domain": c["domain"], "critical": left <= c["lead_weeks"] + 2,
                    "text": f"{c['resource']}: {left} weeks to full, fix takes {c['lead_weeks']} weeks"})
    for d in DR:
        got = d["last_drill_min"]
        bad = got is None or got > d["rto_target_min"]
        said = "never drilled" if got is None else f"last drill took {got} min"
        out.append({"id": d["id"], "domain": d["domain"], "critical": bad,
                    "text": f"{d['service']}: recovery target {d['rto_target_min']} min, {said}"})
    return out


def oncall() -> list[dict]:
    return [{"engineer": n, "tz": tz, "pages": p, "night": nt, "unsustainable": p >= 25 or nt >= 10}
            for n, tz, p, nt in ONCALL]


def ownership_gaps() -> list[str]:
    out = []
    for name, d in DOMAINS.items():
        if not d["owner"]:
            out.append(f"{name}: no owner")
        elif not d["backup"]:
            out.append(f"{name}: only {d['owner']} can run it")
    return out


def scorecard(labels: dict[str, str | None]) -> list[dict]:
    """One row per team: SLO burn, what caused it, and cloud spend against budget."""
    crit = [r for r in risks() if r["critical"]]
    rows = []
    for name, d in DOMAINS.items():
        mine = [s for s in slos() if s["domain"] == name]
        burn = max((s["burn_pct"] for s in mine), default=0)
        causes: dict[str, int] = {}
        for i in INCIDENTS:
            if i["domain"] == name:
                key = labels.get(i["id"]) or "not yet agreed"
                causes[key] = causes.get(key, 0) + i["minutes"]
        over = d["monthly_usd"] - d["budget_usd"]
        if burn >= 100:
            grade, action = "red", "error budget spent: reliability work before features"
        elif over > 0:
            grade, action = "amber", "cost over budget"
        elif any(r["domain"] == name for r in crit):
            grade, action = "amber", "a critical risk is open"
        elif burn >= 75:
            grade, action = "amber", "error budget running low"
        else:
            grade, action = "green", "on track"
        rows.append({"team": name, "owner": d["owner"], "slo": ", ".join(s["service"] for s in mine), "burn_pct": burn,
                     "causes": sorted(causes.items(), key=lambda kv: (-kv[1], kv[0])), "monthly_usd": d["monthly_usd"],
                     "budget_usd": d["budget_usd"], "over_usd": over,
                     "critical": sum(r["domain"] == name for r in crit), "grade": grade, "action": action})
    return rows


def roadmap(labels: dict[str, str | None], weeks: int = TEAM_WEEKS) -> dict:
    crit = {r["id"] for r in risks() if r["critical"]}
    cost = {s["id"]: s["monthly_usd"] for s in COST}
    items = []
    for it in INITIATIVES:
        ev = [i for i in INCIDENTS if labels.get(i["id"]) in it["needs"]]
        minutes = sum(i["minutes"] for i in ev)
        covers = [r for r in it["refs"] if r in crit]
        usd = sum(cost.get(r, 0) for r in it["refs"])
        # One point per incident minute, 60 per critical risk, 1 per $1,000 a month saved.
        value = minutes + 60 * len(covers) + usd // 1000
        items.append(it | {"owner": DOMAINS[it["domain"]]["owner"], "incidents": [i["id"] for i in ev],
                           "minutes": minutes, "critical_refs": covers, "monthly_usd": usd, "value": value,
                           "score": round(value / it["weeks"], 1)})
    items.sort(key=lambda x: (-bool(x["critical_refs"]), -x["score"], x["id"]))
    used = 0
    for it in items:
        it["funded"] = it["value"] > 0 and used + it["weeks"] <= weeks
        used += it["weeks"] if it["funded"] else 0
    covered = {r for it in items if it["funded"] for r in it["critical_refs"]}
    return {"items": items, "weeks": weeks, "used": used, "uncovered": sorted(crit - covered),
            "savings_usd": sum(it["monthly_usd"] for it in items if it["funded"])}


def approve(plan: dict, unread: list[str], accepted: dict[str, str]) -> dict:
    blockers = []
    if unread:
        blockers.append(f"incidents with no agreed cause: {', '.join(unread)}")
    for r in plan["uncovered"]:
        if len(accepted.get(r, "").strip()) < 15:
            blockers.append(f"critical risk {r} is unfunded and has no written acceptance (15 characters or more)")
    for it in plan["items"]:
        if it["funded"] and not it["owner"] and len(accepted.get(it["id"], "").strip()) < 3:
            blockers.append(f"{it['id']} is funded but {it['domain']} has no owner: name one")
    return {"approved": not blockers, "blockers": blockers}


def plan_yaml(plan: dict, accepted: dict[str, str]) -> str:
    def q(s):
        return '"' + s.replace("\\", " ").replace('"', "'").replace("\n", " ") + '"'

    lines = ["kind: OperatingPlan", f"engineer_weeks: {plan['used']}", "funded:"]
    for it in plan["items"]:
        if it["funded"]:
            owner = it["owner"] or accepted.get(it["id"], "").strip()
            lines += [f"  - id: {it['id']}", f"    title: {q(it['title'])}", f"    owner: {q(owner)}",
                      f"    weeks: {it['weeks']}", f"    evidence: [{', '.join(it['incidents'] + it['critical_refs'])}]"]
    lines.append("accepted_risks:" if plan["uncovered"] else "accepted_risks: []")
    lines += [f"  - id: {r}\n    reason: {q(accepted.get(r, ''))}" for r in plan["uncovered"]]
    return "\n".join(lines) + "\n"


def evaluate() -> dict:
    per: dict[str, list[int]] = {}
    misses = []
    for text, truth in HOLDOUT:
        got = baseline(text)
        row = per.setdefault(truth or "unclear (abstain)", [0, 0])
        row[0] += got == truth
        row[1] += 1
        if got != truth:
            misses.append({"text": text, "want": truth, "got": got})
    return {"per_class": {k: {"right": v[0], "of": v[1]} for k, v in per.items()}, "misses": misses,
            "gate": all(v[0] == v[1] for v in per.values())}
