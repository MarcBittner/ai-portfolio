"""Recorded answers of two Claude models to the 40 requests, scored against the answers typed by hand."""

import json
import re
from functools import lru_cache

from .catalog import DATA, TOOLS, company, requests

RECORDINGS = DATA / "recordings"
ROUNDS = 3
SHORT = {"claude-haiku-5-5": "haiku", "claude-sonnet-5-6": "sonnet"}
FREE_TEXT = {"title", "query"}


def _load(path):
    text = path.read_text().strip()
    return json.loads(re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE))


@lru_cache
def answers(model, round_no):
    """Request id to {"sort": ..., "fill": ...} for one model and round, as the helpers saved it."""
    merged = {}
    for path in sorted(RECORDINGS.glob(f"{SHORT[model]}-r{round_no}-b*.json")):
        merged.update(_load(path))
    return merged


def canonical(calls, asker):
    me = company()["people"][asker]
    out = []
    for call in calls:
        args = dict(call.get("args") or {})
        if args.get("person") == me["name"]:
            args["person"] = "me"
        if args.get("team") == "mine":
            args["team"] = me["team"]
        for name in FREE_TEXT & args.keys():
            args[name] = "(text)" if str(args[name]).strip() else ""
        out.append(json.dumps([call.get("tool"), args], sort_keys=True))
    return sorted(out)


def sort_right(req, answer):
    return answer["sort"].get("agent") == req["agent"]


def fill_right(req, fill):
    if canonical(fill.get("calls", []), req["asker"]) != canonical(req["calls"], req["asker"]):
        return False
    return not req["ask"] or bool(fill.get("ask"))


def fill_of(sort_model, fill_model, round_no, rid):
    """The filled-in call when one model sorted and another filled in, for the agent the first one chose."""
    chosen = answers(sort_model, round_no)[rid]["sort"].get("agent")
    own = answers(fill_model, round_no)[rid]
    if chosen == own["sort"].get("agent"):
        return own["fill"]
    if chosen == "none":
        return {"calls": []}
    extra = RECORDINGS / f"{SHORT[fill_model]}-refill.json"
    return _load(extra)[f"r{round_no}:{rid}:{chosen}"]


def score(sort_model, fill_model):
    """Correct sortings and correct calls over all rounds, and the wrong ones."""
    sort_ok = fill_ok = 0
    wrong = []
    for round_no in range(1, ROUNDS + 1):
        for req in requests():
            rid = req["id"]
            sorted_ok = sort_right(req, answers(sort_model, round_no)[rid])
            fill = fill_of(sort_model, fill_model, round_no, rid)
            filled_ok = fill_right(req, fill)
            sort_ok += sorted_ok
            fill_ok += filled_ok
            if not (sorted_ok and filled_ok):
                wrong.append({"round": round_no, "id": rid, "request": req, "fill": fill,
                              "sort": answers(sort_model, round_no)[rid]["sort"].get("agent"),
                              "sort_ok": sorted_ok, "fill_ok": filled_ok})
    total = ROUNDS * len(requests())
    return {"sort": sort_ok, "fill": fill_ok, "total": total, "wrong": wrong}


def known_tool(name):
    return name in TOOLS
