"""Discovery notes + stack + target frameworks -> tasks with owners and risks, each risk with its sources."""

from __future__ import annotations

import re
from typing import Any

from .catalog import TESTS
from .coverage import connected, coverage

_NOTE_RISKS: list[tuple[str, str, str, str]] = [
    ("scp", r"\bSCP\b|service control policy", "high",
     "An organization-level policy can block the read-only role; get an exception agreed before the proof of value."),
    ("saml", r"SAML|single sign-on", "high",
     "SSO-enforced version control rejects unauthorized credentials; use an installed app, not a personal token."),
    ("no-mdm", r"no device management|personal laptops", "medium",
     "Endpoint controls cannot be automated without device management; position it as a roadmap item."),
    ("manual-evidence", r"spreadsheet|by hand|manually", "medium",
     "This evidence stays manual; show the upload workflow instead of promising automation."),
    ("prior-trial", r"competing|trialled|stalled", "medium",
     "A previous trial stalled; learn why and show the exact permission list on day one."),
    ("deadline", r"audit window|deadline|within the quarter|renew", "medium",
     "A hard date drives the deal; build the evaluation plan backwards from it."),
]


def _risks(c: dict[str, Any], cov: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for rid, rx, sev, text in _NOTE_RISKS:
        src = [n["id"] for n in c["notes"] if re.search(rx, n["text"], re.I)]
        if src:
            out.append({"id": rid, "text": text, "severity": sev, "sources": src})
    for s in c["systems"]:
        if not s["connector"]:
            out.append(
                {
                    "id": f"no-connector-{s['id']}",
                    "text": f"{s['detail'].capitalize()} has no connector; plan an evidence upload and log product feedback.",
                    "severity": "medium",
                    "sources": [s["id"]],
                }
            )
    for fw in cov:
        manual = [r["control"] for r in fw["controls"] if r["status"] == "manual"]
        if manual:
            out.append(
                {
                    "id": f"gap-{fw['framework']}",
                    "text": f"{fw['name']}: {len(manual)} of {fw['total']} controls need manual evidence ({fw['pct']}% automatable).",
                    "severity": "high" if fw["pct"] < 50 else "medium",
                    "sources": [f"{fw['framework']}:{m}" for m in manual],
                }
            )
    return out


def _tasks(c: dict[str, Any]) -> list[dict[str, str]]:
    tasks = [
        {"title": "Technical discovery with the security lead", "owner": "Solutions Engineer"},
        {"title": "Agree deal strategy and name the technical champion", "owner": "Account Executive"},
    ]
    for conn in sorted(connected(c)):
        n = len({s for t in TESTS.values() if t["connector"] == conn for s in t["scopes"]})
        tasks.append({"title": f"Send the {conn} access request ({n} read-only permissions)", "owner": "Customer IT"})
    tasks += [
        {"title": "Run the first read-only scan and review the findings together", "owner": "Solutions Engineer"},
        {"title": "Walk the coverage report against the target frameworks", "owner": "Solutions Engineer + Account Executive"},
    ]
    if any(not s["connector"] for s in c["systems"]):
        tasks.append({"title": "Log structured product feedback for systems without a connector", "owner": "Solutions Engineer"})
    tasks.append({"title": "Hand off the validated design to Implementation", "owner": "Solutions Engineer"})
    return tasks


def build_plan(c: dict[str, Any]) -> dict[str, Any]:
    cov = [coverage(c, fw) for fw in c["frameworks"]]
    return {
        "customer": c["id"],
        "tasks": _tasks(c),
        "risks": _risks(c, cov),
        "coverage": cov,
    }
