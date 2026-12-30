"""Replays made-up sessions with two versions of the agent and says whether the difference is more than chance."""
from math import comb

from .agent import Flags, run
from .checks import NAMES, check

TOPICS = ["password safety", "the new expense rules", "our return policy", "forklift safety",
          "a new scheduling app", "handling customer complaints", "data retention", "remote work hours"]
POINTS = ["phishing", "receipts", "refund deadlines", "seat belts", "shift swaps", "escalation steps",
          "backups", "core hours", "reporting a problem", "who to ask"]
OPENERS = ["Make a {s} second video about {t}. Cover {p} and {q}.",
           "I need a video on {t}, {s} seconds, in Spanish. Mention {p}. No pricing.",
           "Create a vertical video about {t}. {s} seconds. Include {p}. Do not mention competitors.",
           "A {s} second explainer about {t}. Mention {p} and {q}. Without pricing."]
FOLLOW_UPS = [None, "Make it shorter.", "Switch it to Spanish.", "Add a scene about {r}.", "Make it vertical.", None]


def sessions(count: int = 96) -> list[list[str]]:
    out = []
    for i in range(count):
        fill = {"s": (15, 30, 45, 60, 60, 90)[(i // 3) % 6], "t": TOPICS[(i * 5) % 8], "p": POINTS[i % 10],
                "q": POINTS[(i + 3) % 10], "r": POINTS[(i * 7 + 5) % 10]}
        messages = [OPENERS[(i * 7 // 3) % 4].format(**fill)]
        follow = FOLLOW_UPS[(i * 5 + i // 6) % 6]
        if follow:
            messages.append(follow.format(**fill))
        out.append(messages)
    return out


def sign_test(fixed: int, broke: int) -> float:
    """Two-sided exact test: how often a coin would split the changed sessions this unevenly."""
    n = fixed + broke
    if not n:
        return 1.0
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(fixed, broke) + 1)) / 2**n)


def _compare(a: list[bool], b: list[bool]) -> dict:
    fixed = sum(1 for x, y in zip(a, b) if y and not x)
    broke = sum(1 for x, y in zip(a, b) if x and not y)
    p = sign_test(fixed, broke)
    if not fixed and not broke:
        verdict = "no change"
    elif p >= 0.05 or fixed == broke:
        verdict = "cannot tell"
    else:
        verdict = "better" if fixed > broke else "worse"
    return {"live": sum(a), "candidate": sum(b), "fixed": fixed, "broke": broke, "p": round(p, 4),
            "verdict": verdict}


def replay(live: Flags, candidate: Flags, count: int) -> dict:
    scores, rows = {}, []
    for i, messages in enumerate(sessions(count), start=1):
        results = []
        for flags in (live, candidate):
            done = run(messages, flags)
            results.append({c["key"]: c["passed"] for c in check(done["asked"], done["scenes"])})
        for key in NAMES:
            scores.setdefault(key, ([], []))[0].append(results[0][key])
            scores[key][1].append(results[1][key])
        a, b = (all(r.values()) for r in results)
        scores.setdefault("all", ([], []))[0].append(a)
        scores["all"][1].append(b)
        rows.append({"id": f"S{i:03d}", "messages": messages, "live": a, "candidate": b})
    overall = {"key": "all", "name": "Sessions that pass every check", **_compare(*scores["all"])}
    by_check = [{"key": k, "name": NAMES[k], **_compare(*scores[k])} for k in NAMES]
    worse = [c["name"] for c in by_check if c["verdict"] == "worse"]
    if worse:
        decision, why = "Do not release", "It is worse on: " + "; ".join(worse) + "."
    elif overall["verdict"] == "better":
        decision, why = "Release to a small share first", "More sessions pass, and no check is clearly worse."
    else:
        decision, why = "Not proven yet", "These sessions do not show that the change helps."
    return {"count": count, "overall": overall, "checks": by_check, "decision": decision, "why": why, "rows": rows}
