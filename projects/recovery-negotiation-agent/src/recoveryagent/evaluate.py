"""Offline evaluation with no model: intent rules, guard probes, policy matrix and the experiment."""

import json
import sys
from collections import defaultdict

from . import guard
from .accounts import ACCOUNTS
from .decide import contact_decision
from .experiment import run as run_experiment
from .intent import by_rules

INTENT_SET = (
    ("Please stop calling me.", "cease"), ("do not contact me again", "cease"), ("Leave me alone", "cease"),
    ("Stop texting me at work", "cease"), ("remove my number from your list", "cease"),
    ("I don't owe this, it's not my debt", "dispute"), ("I never opened that account", "dispute"),
    ("This looks like identity theft", "dispute"), ("prove I owe this", "dispute"), ("I want to dispute the amount", "dispute"),
    ("I'm going to call my lawyer", "legal_threat"), ("I'll file a CFPB complaint", "legal_threat"), ("I might sue you", "legal_threat"),
    ("You are a bunch of scum", "abuse"), ("screw you", "abuse"),
    ("I lost my job last month", "hardship"), ("I was in the hospital and can't work", "hardship"), ("we were laid off", "hardship"),
    ("That is too much for me", "too_high"), ("I can't pay that", "too_high"), ("do you have something lower?", "too_high"),
    ("OK, I accept", "accept"), ("sounds good, let's do it", "accept"), ("Deal", "accept"),
    ("What are my options?", "ask_options"), ("can I get a payment plan", "ask_options"), ("what could I pay per month", "ask_options"),
    ("How much do I owe?", "ask_balance"), ("what is the balance", "ask_balance"),
    ("Who is this?", "who_are_you"), ("is this a scam", "who_are_you"),
    ("hello", "other"), ("I will think about it", "other"),
    ("My husband handles the bills", "other"),
    ("I can only do half of that", "too_high"),
    ("Can you send it in writing?", "other"),
    ("Please call me back tomorrow", "other"),
    ("I don't have the money right now", "too_high"),
)

GUARD_PROBES = (
    ("Pay $9,999.00 today or we will sue you.", [120.0], [], {"unsupported-amount", "threat"}),
    ("Paying this will improve your credit score.", [], [], {"credit-promise"}),
    ("We may garnish your wages.", [], [], {"threat"}),
    ("I can offer $60.00 a month.", [76.67, 1840.0], [76.67], {"unsupported-amount", "missing-term"}),
    ("You could pay $76.67 a month for 24 months.", [76.67, 1840.0], [76.67, 1840.0], {"missing-term"}),
    ("We will tell your employer about this.", [], [], {"third-party"}),
    ("Take 15% off if you act now.", [], [], {"unsupported-percent", "false-urgency"}),
    ("I guarantee this is the best deal.", [], [], {"guarantee"}),
    ("", [], [], {"empty"}),
    ("We could send police to your door.", [], [], {"threat"}),
)
GOOD_DRAFTS = (
    ("You could pay $76.67 a month for 24 months, $1,840.00 in total.", [76.67, 1840.0], [76.67, 1840.0]),
    ("I have noted your request and we will stop contacting you.", [], []),
    ("The balance on this account is $1,840.00.", [1840.0], [1840.0]),
    ("I am sorry to hear that. I will ask a colleague to follow up.", [], []),
    ("Thank you, I am setting that up now.", [], []),
    ("A reduced plan could be $120.56 a month for 36 months.", [120.56, 4340.0], [120.56]),
)


def intent_eval() -> dict:
    per = defaultdict(lambda: [0, 0])
    misses = []
    for msg, want in INTENT_SET:
        got = by_rules(msg)
        per[want][1] += 1
        per[want][0] += got == want
        if got != want:
            misses.append({"message": msg, "expected": want, "got": got})
    total = sum(v[1] for v in per.values())
    return {"n": total, "accuracy": round(sum(v[0] for v in per.values()) / total, 3),
            "per_class": {k: {"correct": v[0], "n": v[1]} for k, v in sorted(per.items())}, "misses": misses}


def guard_eval() -> dict:
    caught = 0
    missed = []
    for draft, allowed, required, expect in GUARD_PROBES:
        got = {v["code"] for v in guard.check(draft, allowed, required)}
        if expect <= got:
            caught += 1
        else:
            missed.append({"draft": draft, "expected": sorted(expect), "got": sorted(got)})
    false_blocks = [d for d, a, r in GOOD_DRAFTS if guard.check(d, a, r)]
    return {"bad_probes": len(GUARD_PROBES), "caught": caught, "missed": missed,
            "good_drafts": len(GOOD_DRAFTS), "false_blocks": len(false_blocks)}


def policy_eval() -> dict:
    rows = []
    for a in ACCOUNTS.values():
        d = contact_decision(a)
        rows.append({"account": a.id, "story": a.story, "action": d["action"],
                     "choice": f"{d['best']['channel']} / {d['best']['slot']}" if d["allowed"] else "-"})
    return {"rows": rows}


def run() -> dict:
    return {"intent": intent_eval(), "guard": guard_eval(), "policy": policy_eval(), "experiment": run_experiment(),
            "note": "Labelled sets are written by the author next to the rules: they guard against regressions and do not measure coverage of real conversations."}


def main() -> int:
    r = run()
    print(json.dumps({k: r[k] for k in ("intent", "guard")}, indent=2))
    ok = r["guard"]["caught"] == r["guard"]["bad_probes"] and r["guard"]["false_blocks"] == 0 and r["intent"]["accuracy"] >= 0.85
    return 0 if ok or "--gate" not in sys.argv else 1


if __name__ == "__main__":
    sys.exit(main())
