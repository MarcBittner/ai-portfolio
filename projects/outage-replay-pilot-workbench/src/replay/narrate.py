"""Code decides, the model narrates. A model draft is kept only if every id it cites is
one it was given, it cites at least one, and every number in it appears in the facts.
Otherwise the deterministic text is shown and the label says why."""

from __future__ import annotations

import json
import re

from replay import llm

_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
_ID = re.compile(r"\[([A-Z]\d+(?:\s*,\s*[A-Z]\d+)*)\]")
_SETTING = re.compile(r"([a-z][\w.]*) (\d+(?:\.\d+)?) -> (\d+(?:\.\d+)?)")
RCA_SYSTEM = ('You are an on-call assistant. Answer with one JSON object only, with these keys in this order: '
              '{"change_id": "<the id of the cause candidate change, it starts with C>", '
              '"log_ids": ["<log id>", "<log id>"], "cause": "<one sentence>"}. '
              'Copy ids from the facts. In "cause" say which change broke what, using only the facts '
              'and keeping the direction of the change.')
NOTE_SYSTEM = ("You write a short follow-up to a prospect's engineering team. In two short "
               "sentences say what the pilot will connect, then copy the Coverage gap item, using "
               "only the facts given. Cite each item id in its own square brackets, like [P2].")


def rca_facts(card_tick: dict) -> tuple[str, list[str], str]:
    top = card_tick["top"]
    lines = [f"Cause candidate change [{top['change']}]: {top['desc']}."]
    if m := _SETTING.search(top["desc"]):
        name, old, new = m.groups()
        way = "DECREASED" if float(new) < float(old) else "INCREASED"
        lines.append(f"Direction: {name} was {way} from {old} to {new}.")
    for e in top["evidence_items"]:
        lines.append(f"[{e['id']}] {e['text']} (minute {e['minute']} from the alert).")
    ids = [e["id"] for e in top["evidence_items"]]
    lines.append(f"The change id is {top['change']}. Log ids: {', '.join(i for i in ids if i != top['change'])}.")
    cites = " ".join(f"[{i}]" for i in ids)
    det = (f"Most likely cause: {top['desc']} ({top['kind']} change {top['change']}), "
           f"followed by new errors. Evidence: {cites}.")
    return "\n".join(lines), ids, det


def render(raw: str) -> str:
    """Turn a {"change_id", "log_ids", "cause"} answer into cited prose; anything else passes through to check()."""
    try:
        d = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
        cause = d["cause"].strip().rstrip(".")
        ids = [str(i).strip("[] ") for i in (d["change_id"], *d["log_ids"])]
    except (ValueError, KeyError, TypeError, AttributeError):
        return raw.strip()
    if not cause:
        return raw.strip()
    cites = " ".join(f"[{i}]" for i in dict.fromkeys(ids) if i and f"[{i}]" not in cause)
    return f"{cause} {cites}".strip() + "."


def wrong_direction(text: str, facts: str) -> bool:
    """True when the text misstates an "old -> new" setting change given in the facts."""
    m = _SETTING.search(facts)
    if not m:
        return False
    name, old, new = m.groups()
    t = _ID.sub("", text).lower()
    num = r"(\d+(?:\.\d+)?)"
    pairs = re.findall(rf"from {num}\w* to {num}", t) + re.findall(rf"{num} ?-> ?{num}", t)
    pairs += [(a, b) for b, a in re.findall(rf"to {num}\w* from {num}", t)]
    if any(pair != (old, new) for pair in pairs):
        return True
    verb = r"(?:decreas|reduc|lower|shr[iu]nk)" if float(new) > float(old) else r"(?:increas|rais|enlarg|grew|grow)"
    keys = [k for k in re.split(r"[._]", name.lower()) if len(k) >= 3 and k not in ("cache", "seconds")]
    key = rf"(?:{'|'.join(map(re.escape, [name.lower(), *keys]))})"
    gap = r"(?:(?:the|a|in|of|db|database|connection|cache)[ ._]+){0,3}"
    return bool(re.search(rf"\b{verb}\w*\s+{gap}{key}", t)
                or re.search(rf"{key}(?:[ _]size|_seconds)?\s+(?:was\s+|has\s+been\s+|being\s+)?{verb}", t)
                or re.search(rf"{key}(?:[ _]size|_seconds)?\s+(?:to|of)\s+{re.escape(old)}\b(?!\s*(?:->|to ))", t))


def note_facts(p: dict) -> tuple[str, list[str], str]:
    shown = [i for i in p["checklist"] if i["group"] in ("Access", "Scope")]
    lines = [f"[{i['id']}] {i['text']}" for i in shown]
    ids = [i["id"] for i in shown]
    gaps = [i for i in shown if i["group"] == "Scope"]
    det = ("Pilot scope: " + ", ".join(c["name"] for c in p["connectors"]) + ". "
           + (f"Main gap: {gaps[0]['text']} [{gaps[0]['id']}]" if gaps
              else "Every replayed incident class is covered."))
    return "\n".join(lines), ids, det


def check(text: str, facts: str, ids: list[str], must: tuple[str, ...] = ()) -> str | None:
    cited = [i.strip() for grp in _ID.findall(text) for i in grp.split(",")]
    if not cited:
        return "it cited no evidence id"
    if bad := [i for i in cited if i not in ids]:
        return f"it cited ids that do not exist ({', '.join(bad)})"
    if missing := [i for i in must if i not in cited]:
        return f"it left out the key item {missing[0]}"
    allowed = set(_NUM.findall(_ID.sub("", facts))) | {"2", "3"}
    stray = [n for n in _NUM.findall(_ID.sub("", text)) if n not in allowed]
    if stray:
        return f"it stated a number that is not in the facts ({stray[0]})"
    if wrong_direction(text, facts):
        return "it misstated the direction of the change"
    return None


def narrate(system: str, facts: str, ids: list[str], deterministic: str, visitor: str = "",
            must: tuple[str, ...] = (), max_tokens: int = 60) -> dict:
    base = {"deterministic": deterministic}
    try:
        r = llm.chat(system, facts, visitor=visitor, max_tokens=max_tokens)
    except llm.GatewayUnavailable as exc:
        return {**base, "text": deterministic, "source": "deterministic",
                "label": f"Deterministic text: no model answered ({exc})."}
    text = render(r["text"])
    problem = check(text, facts, ids, must)
    tier = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
    if problem:
        return {**base, "text": deterministic, "source": "rejected", "model": tier,
                "draft": r["text"],
                "label": f"Model draft rejected because {problem}. Showing the deterministic text."}
    return {**base, "text": text, "source": "model", "model": tier,
            "label": f"Written by {tier}; every id and number checked against the evidence."}
