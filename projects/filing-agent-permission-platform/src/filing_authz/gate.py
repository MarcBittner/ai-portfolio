"""Policy change gate: replay labelled decisions and list every newly granted right."""
from __future__ import annotations

from . import policy as pol
from . import world

# (class, person, agent or None, action, return, expected decision), written by hand from the policy intent.
CASES = [
    ("company isolation", "sam", None, "filing.read", "NW-CA-Q3", "deny"),
    ("company isolation", "maya", None, "filing.read", "BF-CA-Q3", "deny"),
    ("company isolation", "sam", "filing-agent", "filing.prepare", "NW-NY-Q3", "deny"),
    ("company isolation", "pat", None, "filing.read", "BF-CA-Q3", "deny"),
    ("role", "jon", None, "filing.submit", "NW-CA-Q3", "deny"),
    ("role", "jon", None, "taxid.reveal", "NW-CA-Q3", "deny"),
    ("role", "pat", None, "filing.prepare", "NW-CA-Q3", "deny"),
    ("role", "pat", None, "taxid.reveal", "NW-NY-Q3", "deny"),
    ("role", "pat", None, "certificate.approve", "NW-CA-Q3", "deny"),
    ("fine-grained scope", "jon", None, "filing.read", "NW-DE-Q3", "deny"),
    ("fine-grained scope", "lee", None, "filing.read", "NW-TX-Q3", "deny"),
    ("fine-grained scope", "lee", None, "filing.submit", "NW-NY-Q3", "deny"),
    ("fine-grained scope", "lee", None, "certificate.approve", "NW-NY-Q3", "deny"),
    ("agent limits", "maya", "filing-agent", "taxid.reveal", "NW-TX-Q3", "deny"),
    ("agent limits", "maya", "support-agent", "filing.prepare", "NW-CA-Q3", "deny"),
    ("agent limits", "maya", "support-agent", "filing.submit", "NW-NY-Q3", "deny"),
    ("agent limits", "pat", "filing-agent", "filing.prepare", "NW-CA-Q3", "deny"),
    ("approval", "maya", "filing-agent", "filing.submit", "NW-NY-Q3", "needs_approval"),
    ("approval", "ana", "filing-agent", "filing.submit", "NW-DE-Q3", "needs_approval"),
    ("approval", "lee", "filing-agent", "filing.submit", "NW-CA-Q3", "needs_approval"),
    ("normal work", "jon", "filing-agent", "filing.prepare", "NW-CA-Q3", "allow"),
    ("normal work", "jon", None, "filing.read", "NW-NY-Q3", "allow"),
    ("normal work", "maya", None, "filing.submit", "NW-NY-Q3", "allow"),
    ("normal work", "pat", "support-agent", "filing.read", "NW-DE-Q3", "allow"),
    ("normal work", "sam", None, "filing.submit", "BF-CA-Q3", "allow"),
    ("normal work", "lee", None, "certificate.approve", "NW-CA-Q3", "allow"),
]


def _preparers_submit(p: dict) -> None:
    p["roles"]["preparer"].append("filing.submit")
    p["users"]["jon"]["limit"] = 25_000


def _support_agent_prepare(p: dict) -> None:
    p["agents"]["support-agent"]["tools"] = ["filing.read", "filing.prepare"]


def _lee_gets_texas(p: dict) -> None:
    p["users"]["lee"]["jurisdictions"] = ["US-CA", "US-NY", "US-TX"]


def _jon_gets_germany(p: dict) -> None:
    p["users"]["jon"]["jurisdictions"] = ["US-CA", "US-NY", "US-TX", "DE"]


def _certificate_for_preparers(p: dict) -> None:
    p["roles"]["preparer"].append("certificate.approve")
    p["users"]["jon"]["limit"] = 10_000


CHANGES = {
    "preparers-submit": ("Let preparers submit returns up to $25k", _preparers_submit),
    "support-agent-prepare": ("Give the support agent the prepare tool", _support_agent_prepare),
    "jon-germany": ("Add Germany to Jon's scope", _jon_gets_germany),
    "lee-texas": ("Add Texas to Lee's scope", _lee_gets_texas),
    "preparer-certificates": ("Let preparers approve certificates up to $10k", _certificate_for_preparers),
}


def run_cases(p: dict) -> dict:
    rows = []
    for cls, user, agent, action, filing, expected in CASES:
        got = pol.check(p, user, action, filing, agent)["decision"]
        rows.append({"class": cls, "user": user, "agent": agent, "action": action, "filing": filing,
                     "expected": expected, "got": got, "ok": got == expected})
    classes: dict[str, dict] = {}
    for r in rows:
        c = classes.setdefault(r["class"], {"passed": 0, "total": 0})
        c["total"] += 1
        c["passed"] += r["ok"]
    return {"classes": classes, "failures": [r for r in rows if not r["ok"]], "total": len(rows)}


def _rights(p: dict) -> set[tuple[str, str, str]]:
    """Everything a person can do directly, plus everything an agent can start for them."""
    out = pol.all_grants(p)
    for agent in p["agents"]:
        out |= {
            (f"{u} via {agent}", a, f)
            for u in p["users"]
            for a in world.ACTIONS
            for f in world.FILINGS
            if pol.check(p, u, a, f, agent)["decision"] != "deny"
        }
    return out


def review(change: str) -> dict:
    title, apply = CHANGES[change]
    after = pol.default_policy()
    apply(after)
    result = run_cases(after)
    new = sorted(_rights(after) - _rights(pol.default_policy()))
    return {"change": change, "title": title, "passes": not result["failures"], **result,
            "new_grants": [{"user": u, "action": a, "filing": f} for u, a, f in new]}
