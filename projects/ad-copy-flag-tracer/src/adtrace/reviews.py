"""Reviews, their traceable flags, and reviewer feedback. In memory; each browser gets its own workspace."""

import re
import uuid
from collections import OrderedDict

from .data import PRECEDENTS
from .rules import AGENTS, RULES, check, logic, route

_BY_ID = {r["id"]: r for r in RULES}
_REVIEWS: OrderedDict[str, dict] = OrderedDict()
_FEEDBACK: OrderedDict[str, list[dict]] = OrderedDict()
MAX_REVIEWS, MAX_WORKSPACES, MAX_FEEDBACK = 300, 300, 40


def _words(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9$%#]+", s.lower()))


def feedback(ws: str) -> list[dict]:
    return _FEEDBACK.get(ws, [])


def precedent(rule: str, sentence: str, ws: str = "") -> dict | None:
    pool = [p for p in PRECEDENTS if p["rule"] == rule] + [
        {**f, "text": f["sentence"], "date": "this session", "mine": True} for f in feedback(ws) if f["rule"] == rule]
    target = _words(sentence)
    best, best_sim = None, 0.0
    for p in pool:
        words = _words(p["text"])
        sim = len(target & words) / len(target | words) if target | words else 0.0
        if sim >= best_sim:
            best, best_sim = p, sim
    if best is None or best_sim < 0.15:
        return None
    return {k: best.get(k) for k in ("text", "verdict", "note", "date", "mine")} | {"similarity": round(best_sim, 2)}


def create(title: str, industry: str, text: str, ws: str = "") -> dict:
    flags = []
    for i, f in enumerate(check(text, industry)):
        rule = _BY_ID[f["rule"]]
        flags.append({"id": i, **f, "agent": rule["agent"], "agent_name": AGENTS[rule["agent"]],
                      "version": rule["version"], "title": rule["title"], "rule_text": rule["text"],
                      "source": rule["source"], "logic": logic(rule), "history": rule["history"],
                      "precedent": precedent(rule["id"], f["sentence"], ws), "decision": None})
    review = {"id": uuid.uuid4().hex[:12], "title": title, "industry": industry, "text": text,
              "route": route(text, industry), "flags": flags}
    _REVIEWS[review["id"]] = review
    while len(_REVIEWS) > MAX_REVIEWS:
        _REVIEWS.popitem(last=False)
    return review


def get(review_id: str) -> dict:
    return _REVIEWS[review_id]


def decide(review_id: str, flag_id: int, verdict: str, note: str, ws: str) -> dict:
    review = _REVIEWS[review_id]
    if verdict not in ("upheld", "dismissed"):
        raise ValueError("verdict must be upheld or dismissed")
    flag = next(f for f in review["flags"] if f["id"] == flag_id)
    flag["decision"] = {"verdict": verdict, "note": note}
    if ws:
        items = _FEEDBACK.setdefault(ws, [])
        _FEEDBACK.move_to_end(ws)
        items[:] = [x for x in items if not (x["review"] == review_id and x["flag"] == flag_id)]
        items.append({"review": review_id, "flag": flag_id, "rule": flag["rule"], "sentence": flag["sentence"],
                      "ad": review["text"], "industry": review["industry"], "verdict": verdict, "note": note})
        del items[:-MAX_FEEDBACK]
        while len(_FEEDBACK) > MAX_WORKSPACES:
            _FEEDBACK.popitem(last=False)
    return review
