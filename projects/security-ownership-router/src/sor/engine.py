import hashlib
import json
import re

from sor.data import FINDINGS, LABELLED, TEAMS

SLA_DAYS = {"critical": 7, "high": 30, "medium": 90, "low": 180}
VERDICTS = ("real", "noise", "unsure")

_NOISE = re.compile(r"test-only|not shipped|duplicate|already fixed|meant to|never loaded|example file", re.I)
_REAL = re.compile(r"public|without (any )?(credentials|token)|does not check|concatenat|passrole|iam:\*|another tenant", re.I)


def severity(f: dict) -> str:
    if f["exploited"]:
        return "critical"
    score = f["exposure"] * f["impact"]
    return "critical" if score >= 9 else "high" if score >= 6 else "medium" if score >= 2 else "low"


def rules(text: str) -> str:
    if _NOISE.search(text):
        return "noise"
    return "real" if _REAL.search(text) else "unsure"


def parse_verdict(reply: str) -> str | None:
    words = re.findall(r"[a-z]+", reply.lower())
    return words[0] if words and words[0] in VERDICTS else None


def triage(f: dict, model: str | None) -> dict:
    """Who acts next. A model answer can only ever remove human work on low and medium findings."""
    sev, second = severity(f), rules(f["text"])
    agreed = second if model in (None, second) else "unsure"
    if agreed == "real":
        route, human, why = f"team:{f['team']}", False, "routed to the owning team"
    elif agreed == "noise" and sev in ("medium", "low"):
        route, human, why = "closed", False, "both readers call it noise and severity allows auto-close"
    elif agreed == "noise":
        route, human, why = "security", True, f"called noise, but a {sev} finding is only closed by a person"
    else:
        route, human = "security", True
        why = "readers disagree" if model not in (None, second) else "not enough in the text to decide"
    return {"id": f["id"], "severity": sev, "sla_days": SLA_DAYS[sev], "overdue": f["age_days"] > SLA_DAYS[sev],
            "model": model, "rules": second, "route": route, "human": human, "why": why,
            "owner": TEAMS[f["team"]] if route.startswith("team:") else "security on-call" if human else None}


def posture(verdicts: dict, decisions: dict, fixed: list[str]) -> dict:
    """decisions: id -> real|noise set by a person. fixed: ids a team marked fixed and Security validated."""
    rows = []
    for f in FINDINGS:
        t = triage(f, verdicts.get(f["id"]))
        d = decisions.get(f["id"])
        if d == "real":
            t |= {"route": f"team:{f['team']}", "owner": TEAMS[f["team"]]}
        elif d == "noise":
            t |= {"route": "closed", "owner": None}
        if d in ("real", "noise"):
            t["why"] = f"a person called it {d}"
        state = "closed" if t["route"] == "closed" else "waiting on a person" if t["route"] == "security" else "open"
        if f["id"] in fixed and state == "open":
            state = "fixed and validated"
        rows.append(t | {"team": f["team"], "state": state, "age_days": f["age_days"], "text": f["text"]})
    teams = []
    for team, lead in TEAMS.items():
        mine = [r for r in rows if r["team"] == team and r["state"] in ("open", "fixed and validated")]
        within = [r for r in mine if r["state"] == "fixed and validated" or not r["overdue"]]
        teams.append({"team": team, "lead": lead, "open": sum(r["state"] == "open" for r in mine), "counted": len(mine),
                      "within_sla": len(within), "attainment": round(100 * len(within) / len(mine)) if mine else None})
    register = sorted((r for r in rows if r["state"] in ("open", "waiting on a person")),
                      key=lambda r: (list(SLA_DAYS).index(r["severity"]), not r["overdue"], -r["age_days"]))
    return {"rows": rows, "teams": teams,
            "human_rate": round(100 * sum(r["human"] for r in rows) / len(rows)),
            "closed_without_person": sum(r["state"] == "closed" and not r["human"] for r in rows),
            "register": [{k: r[k] for k in ("id", "severity", "team", "state", "overdue", "age_days")} for r in register]}


def quarterly(p: dict) -> str:
    crit = [r for r in p["register"] if r["severity"] == "critical"]
    late = [r for r in p["register"] if r["overdue"]]
    lines = [f"Open risks: {len(p['register'])}, of which {len(crit)} critical and {len(late)} past their deadline."]
    lines += [f"{t['team']} ({t['lead']}): " + (f"{t['within_sla']} of {t['counted']} within deadline" if t["counted"] else "no confirmed findings")
              for t in p["teams"]]
    lines.append(f"A person had to decide on {p['human_rate']}% of findings.")
    lines.append("What this cannot tell you: findings no scanner produced, and whether a fix holds under attack.")
    return "\n".join(lines)


def _digest(prev: str, entry: dict) -> str:
    return hashlib.sha256((prev + json.dumps(entry, sort_keys=True, separators=(",", ":"))).encode()).hexdigest()


GENESIS = "0" * 64


def append(chain: list[dict], entry: dict) -> list[dict]:
    prev = chain[-1]["hash"] if chain else GENESIS
    return chain + [{"entry": entry, "prev": prev, "hash": _digest(prev, entry)}]


def verify(chain: list[dict], head: str | None = None) -> dict:
    """head is the last hash recorded elsewhere; without it a truncated or fully rewritten chain still verifies."""
    prev = GENESIS
    for i, link in enumerate(chain):
        if link.get("prev") != prev or link.get("hash") != _digest(prev, link.get("entry")):
            return {"ok": False, "broken_at": i + 1, "why": f"record {i + 1} does not match its hash"}
        prev = link["hash"]
    if head and prev != head:
        return {"ok": False, "broken_at": len(chain), "why": "the chain does not end at the published head hash"}
    return {"ok": True, "broken_at": None, "why": f"{len(chain)} records verify"}


def flag_alerts(changes: list[dict]) -> list[str]:
    return [f"{c['flag']}: production change by {c['actor']} with no second approver"
            for c in changes if c["env"] == "production" and not c["approved_by"]]


def evaluate() -> dict:
    per = {v: {"right": 0, "of": 0} for v in VERDICTS}
    for text, truth in LABELLED:
        per[truth]["of"] += 1
        per[truth]["right"] += rules(text) == truth
    return {"per_class": per, "gate": all(v["right"] >= v["of"] - 1 for v in per.values())}
