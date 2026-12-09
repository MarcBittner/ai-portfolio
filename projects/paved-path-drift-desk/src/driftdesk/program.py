"""The manager's view: what is open, what is past its deadline, and which paved path removes the most risk."""
import re

from driftdesk import gateway, rules
from driftdesk.paths import PATHS
from driftdesk.samples import ORG


def summary() -> dict:
    items = []
    for team, service, text, live, age in ORG:
        for f in rules.scan(text, live)["findings"]:
            items.append({**f, "team": team, "service": service, "age_days": age,
                          "overdue": age > rules.SLA_DAYS[f["severity"]]})
    teams = {}
    for f in items:
        t = teams.setdefault(f["team"], {"team": f["team"], "open": 0, "critical": 0, "overdue": 0, "risk": 0})
        t["open"] += 1
        t["critical"] += f["severity"] == "critical"
        t["overdue"] += f["overdue"]
        t["risk"] += rules.WEIGHT[f["severity"]]
    roadmap = []
    for key, path in PATHS.items():
        mine = [f for f in items if f["paved_path"] == key]
        risk = sum(rules.WEIGHT[f["severity"]] for f in mine)
        roadmap.append({"path": key, "title": path["title"], "findings": len(mine), "teams": len({f["team"] for f in mine}),
                        "risk": risk, "effort_weeks": path["effort_weeks"], "risk_per_week": round(risk / path["effort_weeks"], 1)})
    roadmap.sort(key=lambda r: (-r["risk_per_week"], r["effort_weeks"]))
    return {"open": len(items), "critical": sum(f["severity"] == "critical" for f in items),
            "overdue": sum(f["overdue"] for f in items), "sla_days": rules.SLA_DAYS,
            "teams": sorted(teams.values(), key=lambda t: -t["risk"]), "roadmap": roadmap}


LIST_OR_FIELDS = re.compile(r"(?m)^\s*(?:\d+[.)]|[-*•])\s|\b\d\.\s+\d\.\s|\b[a-z]+_[a-z]+=")


def _numbers(text):
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def template_memo(s) -> str:
    a, b = s["roadmap"][:2]
    return (f"Open findings: {s['open']}, of which critical: {s['critical']} and past deadline: {s['overdue']}. "
            f"Build \"{a['title']}\" first: it removes {a['risk']} risk points for an estimated {a['effort_weeks']} weeks. "
            f"Then \"{b['title']}\" ({b['risk']} points, {b['effort_weeks']} weeks).")


def memo(use_model: bool, visitor: str = "") -> dict:
    s = summary()
    out = {"text": template_memo(s), "by": "template", "model": {"used": False}}
    if not use_model:
        return out
    facts = f"open={s['open']} critical={s['critical']} past_deadline={s['overdue']}\n" + "\n".join(
        f"{rank}: {r['title']}: risk_points={r['risk']} effort_weeks={r['effort_weeks']} teams={r['teams']}"
        for rank, r in zip(("first", "second", "third"), s["roadmap"], strict=False))
    try:
        reply, tier, label = gateway.chat(
            "Write a roadmap note to engineering leadership in at most 90 words. Plain prose, no list. Use only the "
            "numbers given, do not add or compute new ones.", facts, visitor, max_tokens=180)
    except gateway.GatewayError as e:
        out["model"] = {"used": False, "error": str(e)}
        return out
    invented = sorted(_numbers(reply) - _numbers(facts) - {"1", "2", "3"})
    out["model"] = {"used": True, "tier": tier, "label": label, "invented_numbers": invented}
    first = s["roadmap"][0]["title"].split()[0].lower()
    listed = bool(LIST_OR_FIELDS.search(reply))
    if reply.strip() and not invented and not listed and first in reply.lower():
        out |= {"text": reply.strip(), "by": "model"}
    else:
        out["model"]["rejected"] = ("copies the input as a list instead of writing a note" if listed and not invented else
                                    "states numbers that were not computed: " + ", ".join(invented) if invented
                                    else "does not lead with the top-ranked path")
    return out
