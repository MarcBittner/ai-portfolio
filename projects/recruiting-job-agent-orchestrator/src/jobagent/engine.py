"""Diagnosis, planning and the simulated recruiting world for one search.

Code diagnoses and picks strategies; a model only phrases the result. Specialist agents
act on a simulated environment (`world`) so every outcome is repeatable and testable.
"""

from __future__ import annotations

import copy
import re

TITLE = "Recruiting Job Agent orchestrator"
TAGLINE = (
    "One agent owns a hiring search: it finds the bottleneck, hands the fix to a specialist agent, "
    "remembers what failed, and only acts on candidates with a recruiter's approval."
)

AGENTS = {
    "sourcing": {"label": "Sourcing agent", "external": False},
    "outreach": {"label": "Outreach agent", "external": True},
    "scheduling": {"label": "Interview scheduling agent", "external": True},
}
STRATEGIES = {
    "sourcing": ["adjacent-titles", "remote-expand", "alumni-of-target-companies"],
    "outreach": ["personalised-opening", "team-story", "short-plain"],
    "scheduling": ["propose-three-slots", "recruiter-calendar-hold"],
}
RULES = {
    "JA-PIPE-001": {
        "title": "Pipeline too thin",
        "agent": "sourcing",
        "meaning": "Fewer than half the target number of candidates have been sourced.",
        "severity": 2,
    },
    "JA-REPLY-001": {
        "title": "Candidates are not replying",
        "agent": "outreach",
        "meaning": "At least 20 candidates were contacted and the reply rate is below the floor.",
        "severity": 3,
    },
    "JA-WAIT-001": {
        "title": "Candidates waiting too long for an interview slot",
        "agent": "scheduling",
        "meaning": "Replied candidates have waited longer than the allowed days with no interview booked.",
        "severity": 3,
    },
}
MIN_CONTACTED = 20
PROMOTE_AFTER = 2
LEVELS = {1: "every action needs approval", 2: "actions that touch no candidate run without approval"}

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")


def redact(text: str) -> str:
    return _PHONE.sub("[phone]", _EMAIL.sub("[email]", text))[:200]


def _base(search, sourced, contacted, replied, waiting, world, memory=None, flaky=False):
    return {
        "search": search,
        "target": {"sourced": 60, "reply_floor": 0.15, "max_wait_days": 3},
        "funnel": {"sourced": sourced, "contacted": contacted, "replied": replied, "interviewed": 3},
        "waiting": waiting,
        "memory": memory or [],
        "world": world,
        "flaky": flaky,
    }


WORLD = {
    "sourcing:adjacent-titles": {"sourced": 10},
    "sourcing:remote-expand": {"sourced": 25},
    "sourcing:alumni-of-target-companies": {"sourced": 30},
    "outreach:personalised-opening": {"reply_rate": 0.12},
    "outreach:team-story": {"reply_rate": 0.21},
    "outreach:short-plain": {"reply_rate": 0.18},
    "scheduling:propose-three-slots": {"scheduled": 9},
    "scheduling:recruiter-calendar-hold": {"scheduled": 9},
}
WAITING = [{"candidate": f"C-{i:02d}", "days": d} for i, d in enumerate([5, 5, 4, 4, 4, 3, 2, 1, 1], 1)]

CASES = {
    "thin-pipeline": {
        "label": "Thin pipeline: 12 of 60 sourced",
        "state": _base("R-1042 Senior Payments Engineer", 12, 0, 0, [], WORLD),
    },
    "low-replies": {
        "label": "Low replies: 4 of 80 replied",
        "state": _base(
            "R-1051 Staff Data Engineer",
            70,
            80,
            4,
            [],
            WORLD,
            [
                {
                    "agent": "outreach",
                    "strategy": "generic-template",
                    "result": "failed",
                    "note": "reply rate 5 percent",
                    "by": "agent",
                }
            ],
        ),
    },
    "stalled-scheduling": {
        "label": "Stalled scheduling, flaky calendar tool",
        "state": _base("R-1060 Engineering Manager", 55, 40, 12, WAITING, WORLD, flaky=True),
    },
    "healthy": {"label": "Healthy search: nothing to fix", "state": _base("R-1077 Product Designer", 58, 40, 10, [], WORLD)},
    "edge-cases": {
        "label": "Edge cases: exactly on every threshold",
        "state": _base(
            "R-1088 Security Engineer",
            30,
            20,
            3,
            [{"candidate": "C-90", "days": 3}],
            WORLD,
        ),
    },
}
EXPECTED = {
    "thin-pipeline": {"JA-PIPE-001:R-1042"},
    "low-replies": {"JA-REPLY-001:R-1051"},
    "stalled-scheduling": {"JA-WAIT-001:R-1060"},
    "healthy": set(),
    "edge-cases": set(),
}
COLUMNS = ["search", "sourced", "contacted", "replied", "reply rate", "waiting over limit"]


def req_id(state: dict) -> str:
    return state["search"].split(" ", 1)[0]


def check_shape(state: dict) -> None:
    for key in ("search", "target", "funnel", "waiting", "memory", "world"):
        if key not in state:
            raise KeyError(key)
    for key in ("sourced", "reply_floor", "max_wait_days"):
        float(state["target"][key])
    for key in ("sourced", "contacted", "replied"):
        if int(state["funnel"][key]) < 0:
            raise ValueError(f"{key} is negative")
    if int(state["funnel"]["replied"]) > int(state["funnel"]["contacted"]):
        raise ValueError("replied is higher than contacted")
    for w in state["waiting"]:
        w["candidate"], int(w["days"])
    for m in state["memory"]:
        m["agent"], m["strategy"], m["result"]


def reply_rate(state: dict) -> float:
    f = state["funnel"]
    return f["replied"] / f["contacted"] if f["contacted"] else 0.0


def over_limit(state: dict) -> list[dict]:
    return [w for w in state["waiting"] if w["days"] > state["target"]["max_wait_days"]]


def tried(state: dict, agent: str) -> set[str]:
    return {m["strategy"] for m in state["memory"] if m["agent"] == agent}


def next_strategy(state: dict, agent: str) -> str | None:
    done = tried(state, agent)
    return next((s for s in STRATEGIES[agent] if s not in done), None)


def context_for(state: dict, agent: str) -> list[dict]:
    return [m for m in state["memory"] if m["agent"] == agent][-5:]


def _finding(state, rule, facts, priority):
    spec = RULES[rule]
    agent = spec["agent"]
    strategy = next_strategy(state, agent)
    blocked = "" if strategy else f"every {agent} strategy has been tried; a recruiter decides the next step"
    return {
        "rule": rule,
        "title": spec["title"],
        "agent": agent,
        "subject": req_id(state),
        "severity": spec["severity"],
        "facts": facts,
        "strategy": strategy,
        "fix": f"{AGENTS[agent]['label']} runs '{strategy}'" if strategy else "escalate to the recruiter",
        "external": AGENTS[agent]["external"],
        "blocked": blocked,
        "priority": priority,
        "context": [f"{m['strategy']}: {m['result']}" for m in context_for(state, agent)],
    }


def check(state: dict) -> list[dict]:
    check_shape(state)
    out = []
    f, t = state["funnel"], state["target"]
    if f["sourced"] < t["sourced"] * 0.5:
        gap = round((t["sourced"] - f["sourced"]) * 100 / t["sourced"])
        out.append(_finding(state, "JA-PIPE-001", {"sourced": f["sourced"], "target": t["sourced"]}, gap))
    if f["contacted"] >= MIN_CONTACTED and reply_rate(state) < t["reply_floor"]:
        facts = {"contacted": f["contacted"], "replied": f["replied"], "floor_percent": round(t["reply_floor"] * 100)}
        out.append(_finding(state, "JA-REPLY-001", facts, round((t["reply_floor"] - reply_rate(state)) * 100 * 10)))
    late = over_limit(state)
    if late:
        facts = {"waiting": len(late), "oldest_days": max(w["days"] for w in late), "limit_days": t["max_wait_days"]}
        out.append(_finding(state, "JA-WAIT-001", facts, len(late) * 10 + facts["oldest_days"]))
    return out


def simulate(state: dict, agent: str, strategy: str) -> dict:
    """The specialist agent's effect on the simulated environment."""
    new = copy.deepcopy(state)
    eff = state["world"].get(f"{agent}:{strategy}", {})
    if "sourced" in eff:
        new["funnel"]["sourced"] += eff["sourced"]
    if "reply_rate" in eff:
        new["funnel"]["replied"] = round(new["funnel"]["contacted"] * eff["reply_rate"])
    if "scheduled" in eff:
        keep = sorted(new["waiting"], key=lambda w: -w["days"])[eff["scheduled"] :]
        new["funnel"]["interviewed"] += len(new["waiting"]) - len(keep)
        new["waiting"] = keep
    return new


def summary_row(state: dict) -> dict:
    f = state["funnel"]
    return {
        "search": state["search"],
        "sourced": f["sourced"],
        "contacted": f["contacted"],
        "replied": f["replied"],
        "reply rate": f"{round(reply_rate(state) * 100)} percent" if f["contacted"] else "n/a",
        "waiting over limit": len(over_limit(state)),
    }
