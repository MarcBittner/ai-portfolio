"""Escalation memo to the Head of Engineering. Code computes the facts, the options and the
recommendation; the model writes one summary paragraph that code then checks."""
from __future__ import annotations

import re
from datetime import date, timedelta

from pod_health import llm, risk
from pod_health.data import AS_OF, ITEMS, PEOPLE

ORDER = {"blocked": 0, "unowned": 1, "stalled": 2, "slipping": 3, "poorly_scoped": 4}


def _first(k: str | None) -> str:
    return PEOPLE[k]["name"].split()[0] if k else "nobody"


def facts() -> list[dict]:
    fs = sorted(risk.run(True), key=lambda f: (f["priority"], ORDER[f["kind"]]))
    wip = risk.load()
    for f in fs:
        f["option_a"], f["option_b"] = _options(f, wip)
        f["recommend"] = f["option_a"]
    return fs


def _free_engineer(wip: dict[str, int]) -> str:
    cands = [k for k, p in PEOPLE.items() if k not in ("priya", "hana")
             and not (p["pto"] and p["pto"][0] <= AS_OF <= p["pto"][1])]
    return min(cands, key=lambda k: (wip[k], k))


def _options(f: dict, wip: dict[str, int]) -> tuple[str, str]:
    owner = _first(f["owner"])
    k = f["kind"]
    if k == "blocked":
        return (f"Ask the Head of Engineering to get the compliance owner to sign off by {_plus(3)}.",
                "Ship the check behind a flag with the last approved table and revisit when sign-off lands.")
    if k == "unowned":
        who = _first(_free_engineer(wip))
        return (f"Assign {f['item']} to {who}, who has the fewest open items ({wip[_free_engineer(wip)]}).",
                "Hold it and tell the product manager it starts after the current sprint.")
    if k == "stalled":
        return (f"Pair {owner} with the technical lead for one day to unblock the schema question, then re-plan.",
                f"Move {f['item']} to another engineer and give {owner} the follow-up.")
    if k == "slipping":
        return (f"Cut {f['item']} to the alerts already agreed and drop the rest; {owner} has carried most of the pages.",
                f"Keep the scope and move two of {owner}'s other items.")
    return (f"Write acceptance criteria with the product manager before {owner} continues {f['item']}.",
            "Freeze scope for this sprint and defer new asks.")


def _plus(n: int) -> str:
    return (date.fromisoformat(AS_OF) + timedelta(days=n)).isoformat()


def template(fs: list[dict]) -> str:
    if not fs:
        return "The pod has no verified delivery risks this week."
    top = fs[0]
    return (f"{len(fs)} items need your attention this week; the most urgent is {top['item']} "
            f"({top['detail']}). Each has an owner, a deadline and a recommended next step below.")


WORDS = {w: i for i, w in enumerate(
    ("three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
     "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"), 3)}


UNITS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}


def numbers_in(text: str) -> set[int]:
    nums = {int(x) for x in re.findall(r"\d+", text)}
    low = text.lower()
    for m in re.finditer(r"\btwenty[- ](one|two|three|four|five|six|seven|eight|nine)\b", low):
        nums.add(20 + UNITS[m.group(1)])
    low = re.sub(r"\btwenty[- ](one|two|three|four|five|six|seven|eight|nine)\b", " ", low)
    for w, n in WORDS.items():
        if re.search(rf"\b{w}\b", low):
            nums.add(n)
    return nums


def validate(text: str, fs: list[dict]) -> list[str]:
    ids = {f["item"] for f in fs}
    allowed = {len(fs)}
    for f in fs:
        allowed |= numbers_in(f["detail"]) | {f["days"], f["priority"]}
    problems = [f"cites {t}, which is not a verified finding" for t in sorted(set(re.findall(r"W-\d+", text)) - ids)]
    bare = re.sub(r"W-\d+", "", text)
    problems += [f"states {n}, which is not in the computed facts" for n in sorted(numbers_in(bare) - allowed)]
    problems += [f"overclaims with '{w}'" for w in ("guarantee", "definitely", "always", "never") if w in text.lower()]
    return problems


def draft(visitor: str = "", model: bool = True) -> dict:
    fs = facts()
    bullet = "; ".join(f"{f['item']} {f['title']} ({f['detail']})" for f in fs)
    fb = template(fs)
    if not model:
        return {"summary": {"text": fb, "tier": "offline", "label": "deterministic template"}, "findings": fs,
                "problems": [], "as_of": AS_OF, "open_items": sum(1 for i in ITEMS if i["status"] != "done")}
    out = llm.chat("You write the opening paragraph of a weekly pod-health update to a head of engineering: "
                   "two plain sentences, no lists, no names, only the work-item ids and numbers given.",
                   f"Verified risks: {bullet}.", fb, visitor, max_tokens=110)
    probs = validate(out["text"], fs)
    if probs:
        out = {"text": fb, "tier": "offline",
               "label": "deterministic template (model draft rejected: " + probs[0] + ")"}
    return {"summary": out, "findings": fs, "problems": probs, "as_of": AS_OF,
            "open_items": sum(1 for i in ITEMS if i["status"] != "done")}
