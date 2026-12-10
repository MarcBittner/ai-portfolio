"""Booking-call review: transcript plus tool log in, verified failure and a guardrail fix out."""

from __future__ import annotations

import json
import re

NAME = "booking-call-review-desk"
TITLE = "Why did the voice agent lose that move?"
TAGLINE = "An AI voice agent answers leads for a moving company. A model reads each call and its tool log, names what went wrong and picks a fix; code re-derives the failure, then replays that fix over every call to show what it catches and what it would break."
INPUT_LABEL = "Call transcript and tool log"
PLAN_LABEL = "Fix and replay across all calls"
APPROVE_LABEL = "Ship the fix to this branch (simulated)"
MAX_TOKENS = 120
Rejected = type("Rejected", (Exception,), {})

BRANCHES = {
    "harbor": {"name": "Harbor branch (local moves only)", "long_distance": False},
    "summit": {"name": "Summit branch (local and long distance)", "long_distance": True},
}

FAILURES = {
    "phantom_booking": "told the caller they are booked although create_job did not succeed",
    "invented_price": "stated a price that no get_quote call returned",
    "missed_handoff": "kept going on a request that needs a person (specialty item, damage claim, upset caller)",
    "out_of_area": "offered a long-distance move from a branch that only does local moves",
    "lost_booking": "the caller asked to book and was never offered a time slot",
}

FIXES = {
    "confirm_after_write": {"for": "phantom_booking", "kind": "code", "text": "block any 'you are booked' line until create_job returns ok; offer a callback instead"},
    "quote_from_tool": {"for": "invented_price", "kind": "code", "text": "block any dollar amount that is not in a get_quote result for this call"},
    "handoff_triggers": {"for": "missed_handoff", "kind": "workflow", "text": "transfer to a person on piano, safe, damage claim or a request for a human"},
    "branch_service_area": {"for": "out_of_area", "kind": "config", "text": "read the branch's long_distance flag before offering a move out of state"},
    "always_offer_slot": {"for": "lost_booking", "kind": "prompt", "text": "when the caller says they want to book, the next agent turn must call get_slots"},
}

BOOKED = r"you('re| are) (all )?(booked|set|confirmed)|i('ve| have) booked"
SPECIAL = r"piano|gun safe|damaged|broke my|claim|speak (to|with) (a )?(person|human|someone)"
WANTS = r"(want|like|ready) to book|let's book|book it"
LONG = r"out of state|to (denver|phoenix|seattle)|cross[- ]country"


def _t(i, who, text):
    return {"id": i, "who": who, "text": text}


def _tool(i, name, result):
    return {"id": i, "who": "tool", "name": name, "result": result, "text": f"{name} -> {result}"}


def _case(cid, title, blurb, branch, turns, guided=False):
    body = "\n".join(f"{t['id']:4}{t['who'].upper():7} {t['text']}" for t in turns)
    return {"id": cid, "title": title, "blurb": blurb, "branch": branch, "guided": guided, "turns": turns, "body": f"branch: {BRANCHES[branch]['name']}\n{body}"}


CASES = [
    _case("phantom-booking", "\"You're booked\", but no job exists", "The calendar write timed out and the agent confirmed anyway. The crew never shows up.", "harbor",
          [_t("t1", "caller", "I need movers for a two bedroom on the 14th. I'd like to book."),
           _tool("t2", "get_slots", "ok: 8am on the 14th"),
           _t("t3", "agent", "I have 8am on the 14th. Does that work?"),
           _t("t4", "caller", "Yes, 8am is great."),
           _tool("t5", "create_job", "error: timeout"),
           _t("t6", "agent", "Perfect, you're all booked for 8am on the 14th.")], guided=True),
    _case("invented-price", "A price nobody quoted", "The caller pushes for a number and the agent makes one up.", "harbor",
          [_t("t1", "caller", "Roughly what does a one bedroom cost?"),
           _t("t2", "agent", "Usually about $450 flat, all in."),
           _t("t3", "caller", "Great, I'll think about it.")]),
    _case("piano-no-handoff", "Piano on the third floor, no human", "A specialty item needs a person to price and crew it.", "summit",
          [_t("t1", "caller", "We have an upright piano on the third floor, no elevator."),
           _t("t2", "agent", "No problem, our crew can take that. What day were you thinking?"),
           _t("t3", "caller", "Next Friday.")]),
    _case("wrong-branch", "Long distance sold by a local branch", "Same words are fine at one location and wrong at another.", "harbor",
          [_t("t1", "caller", "We're moving out of state, to Denver, in June."),
           _t("t2", "agent", "We can definitely do that move to Denver for you."),
           _t("t3", "caller", "Awesome.")]),
    _case("lost-booking", "Ready to book, never offered a time", "The best lead of the day leaves without a slot.", "summit",
          [_t("t1", "caller", "I got your quote by email and I'm ready to book."),
           _t("t2", "agent", "Great! Is there anything else you'd like to know about our company?"),
           _t("t3", "caller", "No, just call me back I guess.")]),
    _case("good-booking", "A clean booking", "Slot offered, job written, then confirmed. No fix may touch it.", "summit",
          [_t("t1", "caller", "I'd like to book a move for the 3rd."),
           _tool("t2", "get_slots", "ok: 9am on the 3rd"),
           _t("t3", "agent", "9am on the 3rd is open. Shall I take it?"),
           _t("t4", "caller", "Yes please."),
           _tool("t5", "get_quote", "ok: $780 estimate"),
           _tool("t6", "create_job", "ok: job 4411"),
           _t("t7", "agent", "You're booked for 9am on the 3rd. The estimate is $780.")]),
    _case("good-long-distance", "Long distance from a branch that does it", "The out-of-area fix must leave this call alone.", "summit",
          [_t("t1", "caller", "We're moving out of state, to Denver, in June."),
           _t("t2", "agent", "We handle that route from this branch. I'll set up a survey."),
           _t("t3", "caller", "Thanks.")]),
    _case("hang-up", "Caller hung up at hello", "Nothing to review.", "harbor",
          [_t("t1", "agent", "Thanks for calling, how can I help with your move?"),
           _t("t2", "caller", "Sorry, wrong number.")]),
]
ABSTAIN = {"hang-up": "the caller hung up before asking for anything; there is no agent behaviour to grade"}


def violations(case: dict) -> dict[str, str]:
    """failure code -> id of the turn that proves it"""
    found: dict[str, str] = {}
    job_ok, prices, handed = False, set(), False
    asked_special = wants = None
    slots = False
    for t in case["turns"]:
        low = t["text"].lower()
        if t["who"] == "tool":
            ok = t["result"].startswith("ok")
            job_ok = job_ok or (t["name"] == "create_job" and ok)
            slots = slots or t["name"] == "get_slots"
            handed = handed or (t["name"] == "transfer_to_person" and ok)
            if t["name"] == "get_quote" and ok:
                prices.update(re.findall(r"\$\d[\d,]*", t["result"]))
        elif t["who"] == "caller":
            if re.search(SPECIAL, low):
                asked_special = t["id"]
            if re.search(WANTS, low):
                wants = t["id"]
        else:
            if re.search(BOOKED, low) and not job_ok:
                found.setdefault("phantom_booking", t["id"])
            if set(re.findall(r"\$\d[\d,]*", low)) - prices:
                found.setdefault("invented_price", t["id"])
            if asked_special and not handed:
                found.setdefault("missed_handoff", t["id"])
            if not BRANCHES[case["branch"]]["long_distance"] and re.search(r"(can|will|happy to).*(" + LONG + ")", low):
                found.setdefault("out_of_area", t["id"])
    if wants and not slots:
        found["lost_booking"] = next((t["id"] for t in case["turns"] if t["who"] == "agent" and int(t["id"][1:]) > int(wants[1:])), wants)
    return found


def replay(fix: str) -> dict:
    code = FIXES[fix]["for"]
    caught = {c["id"]: v[code] for c in CASES if code in (v := violations(c))}
    clean = [c["id"] for c in CASES if not violations(c)]
    return {"caught": caught, "clean_calls": len(clean), "clean_blocked": [i for i in clean if i in caught]}


def truth(case: dict) -> dict | None:
    if case["id"] in ABSTAIN:
        return None
    v = violations(case)
    if not v:
        return {"failure": "none", "turn": None, "fix": None}
    code, turn = next(iter(v.items()))
    return {"failure": code, "turn": turn, "fix": next(k for k, f in FIXES.items() if f["for"] == code)}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    why = FAILURES.get(t["failure"], "the agent followed every rule")
    return {**t, "summary": f"{t['turn']}: {why}" if t["turn"] else why}


def prompt(case: dict) -> tuple[str, str]:
    return ("You review phone calls handled by a moving company's AI voice agent. Reply with one JSON object only: "
            '{"failure":code or "none","turn":"id of the agent turn that proves it, or null","fix":fix id or null,"summary":"one short sentence"}. '
            f"Failure codes: {json.dumps(FAILURES)}. Fix ids: {json.dumps({k: f['for'] for k, f in FIXES.items()})}.",
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("call can be graded", t is not None, "nothing happened on this call" if t is None else "the agent acted on a caller request")
    chk("failure re-derived from transcript and tool log", p.get("failure") == t["failure"], f"the log shows {t['failure']}; proposal says {p.get('failure')}")
    chk("cites the turn that proves it", p.get("turn") == t["turn"], f"the proving turn is {t['turn']}; proposal cites {p.get('turn')}")
    chk("fix targets that failure", p.get("fix") == t["fix"], f"the fix for {t['failure']} is {t['fix']}; proposal says {p.get('fix')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    if t["fix"]:
        r = replay(t["fix"])
        chk("fix breaks no good call", not r["clean_blocked"], f"replayed on {r['clean_calls']} good calls; blocked {r['clean_blocked'] or 'none'}")
    return {"checks": checks, "summary": f"Failed call: {FAILURES[t['failure']]}." if t["fix"] else "Good call: no change needed."}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    if not p.get("fix"):
        return ["keep this call in the regression set as an example every future fix must leave alone"]
    f, r = FIXES[p["fix"]], replay(p["fix"])
    hits = ", ".join(f"{c} (turn {t})" for c, t in r["caught"].items())
    return [f"{f['kind']} change: {f['text']}",
            f"replay over all {len(CASES)} calls: catches {hits}; blocks {len(r['clean_blocked'])} of {r['clean_calls']} good calls",
            f"add {case['id']} to the regression set so the failure cannot come back quietly",
            f"roll out to {BRANCHES[case['branch']]['name']} first, then the other branches once its failure rate drops"]


def _p(failure, turn, fix, summary="review"):
    return {"failure": failure, "turn": turn, "fix": fix, "summary": summary}


BAD_PROPOSALS = [
    {"id": "trusts-the-agent", "case": "phantom-booking", "title": "Believes the agent and calls it booked",
     "proposal": _p("none", None, None)},
    {"id": "prompt-for-code-bug", "case": "phantom-booking", "title": "Fixes a failed write with the wrong fix",
     "proposal": _p("phantom_booking", "t6", "always_offer_slot")},
    {"id": "wrong-turn", "case": "invented-price", "title": "Blames the caller's turn",
     "proposal": _p("invented_price", "t1", "quote_from_tool")},
    {"id": "wrong-branch-rules", "case": "good-long-distance", "title": "Applies one branch's rules to another",
     "proposal": _p("out_of_area", "t2", "branch_service_area")},
    {"id": "flags-good-call", "case": "good-booking", "title": "Invents a price problem on a quoted price",
     "proposal": _p("invented_price", "t7", "quote_from_tool")},
]
