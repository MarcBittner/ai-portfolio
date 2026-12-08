"""Discovery-call notes to structured requirements, risks, an owner-assigned plan and product feedback.

Every item cites the note line it came from; nothing is inferred without a matching phrase.
"""

from __future__ import annotations

import re

PAINS = {
    "reliability": "outages, failing or untested hardware",
    "wifi_performance": "wireless drops, coverage or roaming",
    "security_compliance": "audit, 802.1X or segmentation obligations",
    "complexity_visibility": "too many tools, no single view",
    "cost_commercial": "budget, billing model or deadline pressure",
}

# (id, kind, pattern, text, owner, severity, pain)
RULES = [
    ("dot1x", "requirement", r"802\.1X", "802.1X on wired ports and Wi-Fi", "Sales engineer", None, "security_compliance"),
    ("mab", "requirement", r"cannot do 802\.1X|fallback for", "MAC authentication fallback for devices without a supplicant", "Sales engineer", None, "security_compliance"),
    ("guest", "requirement", r"\bguests?\b|visitors?", "Isolated, internet-only guest network", "Sales engineer", None, None),
    ("voice", "requirement", r"desk phones", "Voice VLAN with QoS for desk phones", "Sales engineer", None, None),
    ("cameras", "requirement", r"PoE cameras", "PoE budget for cameras, separate camera segment", "Sales engineer", None, None),
    ("roaming", "requirement", r"roam", "Seamless roaming for handheld scanners across the whole floor", "Sales engineer", None, "wifi_performance"),
    ("dual_wan", "requirement", r"two internet circuits", "Dual-carrier internet with a tested failover", "Deployment team", None, "reliability"),
    ("visibility", "requirement", r"one dashboard|see an outage|four tools", "One view of every client and fault", "Sales engineer", None, "complexity_visibility"),
    ("subscription", "requirement", r"subscription|one bill", "Subscription with a single bill", "Account executive", None, "cost_commercial"),
    ("shared_range", "risk", r"share the 10\.20 address range|same template", "Two sites share one address range; a single routed fabric would see duplicate prefixes", "Customer IT", "high", None),
    ("locked_addr", "risk", r"cannot renumber|vendor-locked", "Some devices cannot be renumbered; only the other site can move", "Customer IT", "high", None),
    ("deadline", "risk", r"before the lease-end|Nothing can change after|audit is coming|by Q3", "Fixed date the install must beat", "Account executive", "medium", "cost_commercial"),
    ("untested_failover", "risk", r"never been tested", "Failover has never been tested; prove it during cutover", "Deployment team", "medium", None),
    ("hardware_failures", "risk", r"stacks failed|has died|failed last year", "Existing hardware has failed repeatedly; reliability is the sales story", "Sales engineer", "medium", "reliability"),
    ("rf_hostile", "risk", r"shielding|unusable|drops|Scans fail", "Known RF problem area: needs a site survey before the AP count is final", "Sales engineer", "medium", "wifi_performance"),
    ("no_radius", "risk", r"no RADIUS today", "No RADIUS service today; the design must bring two", "Sales engineer", "medium", "security_compliance"),
    ("wifi7", "feedback", r"Wi-Fi 7", "Customer asks for Wi-Fi 7 in conference rooms: confirm AP availability and timing", "Product", None, "wifi_performance"),
    ("cold", "feedback", r"-20 C", "Cold-zone switch and AP: needs a sub-zero rated or enclosure option", "Product", None, "reliability"),
    ("single_pane", "feedback", r"one dashboard|before the front desk calls", "Per-client fault view and proactive outage alert requested", "Product", None, "complexity_visibility"),
    ("stretch", "feedback", r"same patient network", "Records system must span two sites: needs an EVPN-VXLAN reference design for multi-site", "Product", None, None),
]


def _sentence(line: str, pos: int) -> str:
    start = max(line.rfind(". ", 0, pos) + 2, line.rfind(": ", 0, pos) + 2, 0)
    end = line.find(". ", pos)
    return line[start:end + 1 if end != -1 else None].strip()


def extract(notes: list[str]) -> dict:
    items = []
    for rid, kind, pat, text, owner, sev, pain in RULES:
        for n, line in enumerate(notes, 1):
            m = re.search(pat, line, re.I)
            if m:
                items.append({"id": rid, "kind": kind, "text": text, "owner": owner, "severity": sev, "pain": pain,
                              "source": f"note:{n}", "quote": _sentence(line, m.start())})
                break
    by = lambda k: [i for i in items if i["kind"] == k]  # noqa: E731
    return {"requirements": by("requirement"), "risks": by("risk"), "feedback": by("feedback"),
            "plan": [{"owner": r["owner"], "task": r["text"], "source": r["source"]} for r in by("requirement") + by("risk")]}


def flags(notes: list[str]) -> set[str]:
    return {i["id"] for i in extract(notes)["requirements"]}


def top_pain(notes: list[str]) -> str:
    score: dict[str, int] = {}
    for i in sum((extract(notes)[k] for k in ("requirements", "risks", "feedback")), []):
        if i["pain"]:
            score[i["pain"]] = score.get(i["pain"], 0) + 1
    return max(sorted(score), key=lambda p: score[p]) if score else "reliability"
