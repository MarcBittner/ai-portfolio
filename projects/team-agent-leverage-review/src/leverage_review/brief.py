"""1:1 coaching brief. Findings and numbers come from code; a model may only reword them."""

import re

PR_ID = re.compile(r"PR-\d+")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
CLAIM_WORDS = re.compile(r"\b(saves?|saved|saving|faster|speed(?:s|ed)?[- ]?up)\b", re.I)
MAX_LEN = 320


def evidence(prs: list[dict], m: dict) -> dict:
    mine = [p for p in prs if p["uid"] == m["uid"]]
    assisted = [p for p in mine if p["assisted"]]
    fast = sorted(assisted, key=lambda p: p["cycle_h"])[:2]
    fixes = [p for p in assisted if p["fix_h"] > 0][:2]
    untested = [p for p in assisted if not p["tests_added"]][:2]
    return {"fast": fast, "fixes": fixes, "untested": untested}


def facts(prs: list[dict], m: dict) -> dict:
    """The only numbers and PR ids a brief may contain."""
    ev = evidence(prs, m)
    nums = {"1"} | {str(abs(v)) for k, v in m.items() if isinstance(v, int | float) and k != "uid"}
    nums |= {str(abs(x)) for x in m.get("adjusted_ci_pct", [])}
    nums |= (
        {str(m["median_assisted_h"]), str(m["median_plain_h"])} if "median_plain_h" in m else set()
    )
    nums |= {str(abs(m["claim_gap_pct"]))} if "claim_gap_pct" in m else set()
    ids = {p["id"] for k in ev.values() for p in k}
    return {"numbers": nums, "pr_ids": ids, "mine": {p["id"] for p in prs if p["uid"] == m["uid"]}}


def rules_brief(prs: list[dict], m: dict, name: str) -> dict:
    ev = evidence(prs, m)
    cite = lambda ps: ", ".join(p["id"] for p in ps)  # noqa: E731
    v = m["verdict"]
    if v == "TOO_LITTLE":
        return {
            "strength": f"{name} has {m['n']} PRs in the window, {m['n_assisted']} assisted "
            f"and {m['n_plain']} plain.",
            "growth": "Too few PRs in one arm to say whether the agent helps. No claim made.",
            "ask": "What have you tried with the agent so far, and what would you want to try next?",
            "cites": [],
        }
    if v == "SAVES":
        strength = (
            f"Assisted PRs take a median {m['median_assisted_h']} h against "
            f"{m['median_plain_h']} h plain: a {m['adjusted_saving_pct']}% saving after counting "
            f"follow-up fixes (interval {m['adjusted_ci_pct'][0]} to {m['adjusted_ci_pct'][1]}%). "
            f"Fastest assisted: {cite(ev['fast'])}."
        )
    elif v == "REWORK_OFFSET":
        strength = (
            f"Assisted PRs merge {m['raw_saving_pct']}% faster, but {m['fix_rate_assisted_pct']}% "
            f"need a follow-up fix against {m['fix_rate_plain_pct']}% plain, so the net saving "
            f"is {m['adjusted_saving_pct']}%. Fixes: {cite(ev['fixes'])}."
        )
    else:
        strength = (
            f"No clear difference: assisted median {m['median_assisted_h']} h, plain "
            f"{m['median_plain_h']} h, net {m['adjusted_saving_pct']}% "
            f"(interval {m['adjusted_ci_pct'][0]} to {m['adjusted_ci_pct'][1]}%). "
            f"Fastest assisted: {cite(ev['fast'])}."
        )
    growth = _growth(m, ev, cite)
    ask = {
        "SAVES": "Which tasks gave you the saving, and could a teammate copy the way you prompt?",
        "REWORK_OFFSET": "Where do the follow-up fixes come from: the prompt, the review or the tests?",
        "NO_CHANGE": "Which kinds of task did you reach for the agent on, and was it the right ones?",
    }[v]
    cites = sorted(set(PR_ID.findall(strength + " " + growth)))
    return {"strength": strength, "growth": growth, "ask": ask, "cites": cites}


def _growth(m: dict, ev: dict, cite) -> str:
    parts = []
    if m["tests_dropping"]:
        parts.append(
            f"Tests are added on {m['tests_assisted_pct']}% of assisted PRs against "
            f"{m['tests_plain_pct']}% of plain ones. Untested: {cite(ev['untested'])}."
        )
    if not m["claim_holds"]:
        parts.append(
            f"Self-reported estimate is {m['claimed_pct']}%; measured is {m['adjusted_saving_pct']}%. "
            "Talk through the gap before it goes into planning."
        )
    return " ".join(parts) or "Nothing to correct on the measured numbers."


def validate(reply: object, f: dict, verdict: str) -> tuple[dict | None, list[str]]:
    """Accept a model brief only if every claim in it is checkable against the facts."""
    problems: list[str] = []
    if not isinstance(reply, dict):
        return None, ["reply is not a JSON object"]
    out = {}
    for key in ("strength", "growth", "ask"):
        text = reply.get(key)
        if not isinstance(text, str) or not text.strip():
            problems.append(f"{key}: missing")
            continue
        text = text.strip()
        if len(text) > MAX_LEN:
            problems.append(f"{key}: too long")
        for pid in PR_ID.findall(text):
            if pid not in f["mine"]:
                problems.append(f"{key}: {pid} is not this engineer's PR")
            elif pid not in f["pr_ids"]:
                problems.append(f"{key}: {pid} is not evidence the measurement used")
        for num in NUMBER.findall(PR_ID.sub("", text)):
            if num not in f["numbers"]:
                problems.append(f"{key}: number {num} was not computed")
        if verdict in ("NO_CHANGE", "TOO_LITTLE") and CLAIM_WORDS.search(text):
            problems.append(f"{key}: claims a time saving the measurement does not show")
        out[key] = text
    if problems:
        return None, problems
    out["cites"] = sorted({pid for t in out.values() for pid in PR_ID.findall(t)})
    return out, []
