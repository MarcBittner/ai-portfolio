"""Counts the figures from a leader's rows and puts a conversation together from the three choices."""

import re
from dataclasses import dataclass
from statistics import median

from .records import RECORDS
from .talks import TALKS

WORDS = ["none", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]


@dataclass(frozen=True)
class Figure:
    value: int
    table: str
    rows: list[str]
    what: str

    @property
    def shown(self) -> str:
        return WORDS[self.value] if self.value < len(WORDS) else str(self.value)


def _count(table, rows, what, value=None):
    ids = [r["id"] for r in rows]
    return Figure(len(ids) if value is None else value, table, ids, what)


def _nadia(r):
    changes = r["changes"]
    hers = [c for c in changes if c["approver"] == "Nadia"]
    others = [c for c in changes if c["approver"] not in (None, "Nadia")]
    return {
        "total": _count("changes", changes, "changes opened"),
        "by_her": _count("changes", hers, "changes Nadia approved"),
        "over_day": _count("changes", [c for c in hers if c["wait"] > 24], "waited more than a day for Nadia"),
        "wait_her": _count("changes", hers, "typical hours waiting for Nadia (the middle one)",
                           round(median(c["wait"] for c in hers))),
        "wait_other": _count("changes", others, "typical hours waiting for anyone else (the middle one)",
                             round(median(c["wait"] for c in others))),
        "ravi_billing": _count("changes", [c for c in hers if c["author"] == "Ravi" and c["service"] == "billing"],
                               "Ravi's billing changes that Nadia approved"),
    }


def _tom(r):
    changes = r["changes"]
    moving = [c for c in changes if c["team"] != "payments"]
    [m for m in r["calendar"] if m["who"] in ("Omar", "Lena")]
    leads = [m for m in r["calendar"] if m["who"] in ("Omar", "Lena")]
    told_day = next(m for m in r["calendar"] if m["what"] == "Reorganization briefing")
    since = r["calendar"][r["calendar"].index(told_day) + 1:]
    return {
        "leads": _count("calendar", leads, "leads who lose people", len({m["who"] for m in leads})),
        "open_moving": _count("changes", [c for c in moving if c["wait"] is None], "unfinished changes that move"),
        "drafts": _count("calendar", [m for m in since if m["what"] == "Blocked: draft announcement"],
                         "times blocked to draft the announcement"),
        "lead_meetings": _count("calendar", [m for m in since if m["who"] in ("Omar", "Lena")],
                                "meetings with Omar or Lena since Tom was told"),
    }


def _ines(r):
    changes = r["changes"]
    asked = [c for c in changes if c["asked_by"] != "platform"]
    updates = [t for t in r["told"] if t["from"] == "Ines" and t["to"] == "Executives"]
    return {
        "total": _count("changes", changes, "changes opened"),
        "asked": _count("changes", asked, "changes another team asked for"),
        "long": _count("changes", [c for c in asked if c["wait"] is not None and c["wait"] > 48],
                       "of those, waited more than two days"),
        "updates": _count("told", updates, "updates Ines sent the executives"),
        "team_news": _count("told", [t for t in updates if re.search(r"product|payments|data", t["what"], re.IGNORECASE)],
                            "updates that say what another team got"),
    }


_FIGURES = {"nadia": _nadia, "tom": _tom, "ines": _ines}


def figures(leader: str) -> dict[str, Figure]:
    return _FIGURES[leader](RECORDS[leader])


def seen(leader: str, choices) -> bool:
    """Whether the leader has said what lies behind the goal by the time of these choices."""
    points = TALKS[leader]["points"]
    return any(points[i][c]["surfaces"] for i, c in enumerate(choices[:2]))


def _fill(template: str, known: dict[str, Figure]) -> dict:
    parts = []
    for i, piece in enumerate(re.split(r"\{(\w+)\}", template)):
        if i % 2:
            shown = known[piece].shown
            before = parts[-1]["text"] if parts else ""
            if not before.strip() or re.search(r"[.?!]\s+$", before):
                shown = shown.capitalize()
            parts.append({"text": shown, "figure": piece})
        elif piece:
            parts.append({"text": piece})
    return {"parts": parts}


def _lines(raw, known):
    """An answer is the leader's line, or a list in which ("coach", text) is a follow-up by the coach."""
    lines = []
    for item in raw if isinstance(raw, list) else [raw]:
        who, text = item if isinstance(item, tuple) else ("leader", item)
        lines.append({"who": who, **_fill(text, known)})
    return lines


def talk(leader: str, choices) -> dict:
    t, known = TALKS[leader], figures(leader)
    def fill(text):
        return _fill(text, known)

    turns = []
    for i, choice in enumerate(choices):
        option = t["points"][i][choice]
        answers = t["answers"][i] if i == 0 else t["answers"][i][seen(leader, choices[:i])]
        turns.append({
            "choice": choice,
            "lines": _lines([("coach", option["say"])], known) + _lines(answers[choice], known),
            "effect": fill(option["effect"]),
        })
    out = {"leader": leader, "choices": "".join(choices), "turns": turns, "options": []}
    if len(choices) < 3:
        out["options"] = [{"id": key, **fill(o["say"])} for key, o in t["points"][len(choices)].items()]
        return out

    end = (seen(leader, choices), choices[2])
    step, later = t["steps"][end], t["later"][end]
    out["note"] = {
        "goal": fill(t["note_goal"]),
        "behind": fill(t["behind"][end[0]]),
        "step": fill(step["step"]),
        "day": fill(step["day"]),
        "sign": fill(step["sign"]),
        "next_first": fill(step["next_first"]),
    }
    out["later"] = {
        "outcome": later["outcome"],
        "lines": _lines([("coach", step["next_first"])] + later["lines"], known),
        "smaller": {k: fill(v) for k, v in later["smaller"].items()} if "smaller" in later else None,
    }
    return out


def figure_list(leader: str) -> dict:
    return {k: {"value": f.value, "table": f.table, "rows": f.rows, "what": f.what} for k, f in figures(leader).items()}
