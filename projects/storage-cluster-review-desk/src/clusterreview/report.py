"""Weekly leadership report. Code writes the facts; a model may word the summary, and code checks it."""

from __future__ import annotations

import re
from typing import Any

from . import data, llm, review

SYSTEM = (
    "You write the opening paragraph of a weekly reliability report from an SRE manager to executives. "
    "Plain English, at most 110 words, no lists. Use only the facts given. Name every cluster that needs action now. "
    "Do not add numbers, dates or causes that are not in the facts."
)


def facts(per_night: int) -> list[str]:
    out = [f"Week of {data.AS_OF.isoformat()}."]
    act = [r["cluster"] for r in review.overview(per_night) if r["verdict"] == "act now"]
    out.append("Clusters needing action now: " + (", ".join(act) or "none") + ".")
    for s in review.sla():
        if s["state"] != "within":
            out.append(
                f"SLA {s['state']}: {s['cluster']} has used {s['downtime_min']} of {s['budget_min']} "
                f"allowed downtime minutes against a {s['sla']}% contract."
            )
    for f in review.signals():
        if f["status"] == "developing":
            out.append(
                f"Developing on {f['cluster']}: {f['label'].lower()} at {f['now']} {f['unit']}, "
                f"about {f['days_to_limit']} days from the {f['limit']:g} {f['unit']} page threshold."
            )
    for p in review.action_plans():
        out.append(
            f"Recurring cause: {p['cause']} ({len(p['incidents'])} incidents, {p['minutes']} minutes). "
            f"{p['owner']} owns the fix, due {p['due']}."
        )
    missed = review.patch_plan(per_night)
    late = [f"{r['id']} on {r['cluster']}" for r in missed["rows"] if not r["met"]]
    out.append(
        f"Patching at {per_night} hosts a night misses {missed['missed']} contractual deadlines"
        + (": " + ", ".join(late) if late else "") + "."
    )
    return out


def _numbers(text: str) -> set[str]:
    return {n.rstrip("0").rstrip(".") if "." in n else n for n in re.findall(r"\d+(?:\.\d+)?", text)}


LATE = r"\b(?:miss(?:es|ed|ing)?|late|overdue)\b"
NOT_LATE = rf"\b(?:no|zero|0|none|not|without)\b[^,;]{{0,40}}?{LATE}|{LATE}\s+(?:0|no|zero)\b"
OVER = r"\b(?:exceed\w*|breach\w*)\b"


def _contradictions(draft: str, source: str) -> list[str]:
    problems = []
    paging = {f["cluster"] for f in review.signals() if f["status"] == "paging"}
    for sentence in re.split(r"(?<=[.!?])\s+", draft.lower()):
        if (
            "misses 0 contractual deadlines" in source
            and re.search(r"patch|deadline", sentence)
            and re.search(LATE, re.sub(NOT_LATE, "", sentence))
        ):
            problems.append("says a patch deadline is missed when none is")
        named = set(re.findall(r"\b[a-z]{2}-[a-z]+-\d{3}\b", sentence))
        if re.search(OVER, sentence) and named - paging:
            problems.append("says a limit is exceeded on a cluster that is still under it")
    return sorted(set(problems))


def check(draft: str, known: list[str]) -> list[str]:
    source = " ".join(known)
    problems = []
    extra = sorted(_numbers(draft) - _numbers(source))
    if extra:
        problems.append("states figures that are not in the facts: " + ", ".join(extra))
    names = {c.name for c in data.CLUSTERS}
    unknown = sorted(set(re.findall(r"\b[a-z]{2}-[a-z]+-\d{3}\b", draft)) - names)
    if unknown:
        problems.append("names clusters that do not exist: " + ", ".join(unknown))
    act = re.search(r"Clusters needing action now: (.*)\.", source)
    missing = [n for n in (act[1].split(", ") if act else []) if n in names and n not in draft]
    if missing:
        problems.append("leaves out clusters that need action: " + ", ".join(missing))
    return problems + _contradictions(draft, source)


def build(per_night: int, use_model: bool, visitor: str = "") -> dict[str, Any]:
    known = facts(per_night)
    plain = " ".join([known[1], *[k for k in known if k.startswith("Developing")][:2], known[-1]])
    reply, problems, draft, limited = None, [], None, False
    if use_model:
        try:
            reply = llm.chat(SYSTEM, "Facts:\n" + "\n".join(known), visitor=visitor, max_tokens=260)
        except llm.LimitReached:
            limited = True
    if reply:
        draft, problems = reply.text, check(reply.text, known)
    source = llm.source_label(reply, bool(problems))
    if limited:
        source = "offline rules (free model limit reached)"
    return {
        "summary": draft if draft and not problems else plain,
        "source": source, "rejected_draft": draft if problems else None, "problems": problems, "facts": known,
    }
