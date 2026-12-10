"""A model proposes a regex for one broken rule. Replay decides whether it is accepted."""

from __future__ import annotations

import re

from . import engine, llm
from .data import ALERTS

SYSTEM = (
    "You write one Python regular expression used to correlate alerts. It is used with re.search "
    "and is case-sensitive unless it starts with (?i). The old platform ignored case, so always "
    "start with (?i). Example: the old glob web-* becomes (?i)^web- . Reply with the regex only: "
    "no operator names, no quotes, no slashes, no explanation."
)
BAD_EXAMPLE = {"extract": r"(?P<{g}>\S)", "match": r"."}


def broken_slot(rule: dict, fixes: dict[str, str]) -> str | None:
    """The first slot whose repair moves this rule closer to the old behaviour."""
    policy = engine.build_policy(rule, fixes)
    if engine.compare(rule, policy)["parity"]:
        return None
    open_slots = [s for s in engine.slots(policy) if s not in fixes]
    base = _score(rule, policy)
    for s in open_slots:
        if _score(rule, engine.apply_fix(policy, s, known_good(rule, s))) < base:
            return s
    return open_slots[0] if open_slots else None


def _score(rule: dict, policy: dict) -> int:
    c = engine.compare(rule, policy)
    return len(c["missed"]) + len(c["extra"]) + (c["total"] - c["same"])


def known_good(rule: dict, slot: str) -> str:
    """Deterministic repair derived from the old rule's own semantics."""
    if slot == "extract":
        return "(?i)" + rule["extract"]["pattern"]
    _, op, value = engine._parse(rule["filter"][int(slot)])
    if op == "like":
        body = ".*".join(re.escape(part) for part in value.split("*")).replace("\\-", "-")
        return f"(?i)^{body}$"
    return "(?i)" + value


def _prompt(rule: dict, policy: dict, slot: str) -> str:
    if slot == "extract":
        ex = policy["extract"]
        return (
            f"Current extraction regex on field '{ex['field']}': {ex['pattern']}\n"
            f"It must keep the named group (?P<{policy['group_by'][0]}>...) and ignore case."
        )
    c = policy["conditions"][int(slot)]
    _, op, value = engine._parse(rule["filter"][int(slot)])
    old = f"{'glob' if op == 'like' else 'pattern'} {value}"
    cmp = engine.compare(rule, policy)
    by_id = {a["id"]: a[c["field"]] for a in ALERTS}
    must = [by_id[i] for i in cmp["missed"]][:4]
    must_not = [by_id[i] for i in cmp["extra"]][:4]
    return (
        f"Old {old} (case ignored). Write the equivalent Python regex.\n"
        f"Must match: {must or 'everything it matches now'}\nMust NOT match: {must_not or 'unrelated alerts'}"
    )


def clean(text: str) -> str:
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip() and not ln.startswith("```")]
    if not lines:
        return ""
    s = lines[0].strip("`").strip()
    if len(s) > 1 and s[0] == s[-1] and s[0] in "'\"/":
        s = s[1:-1]
    return s


def evaluate(rule: dict, fixes: dict[str, str], slot: str, pattern: str) -> dict:
    before = engine.build_policy(rule, fixes)
    if err := engine.check_pattern(before, slot, pattern):
        return {"accepted": False, "reason": err}
    after = engine.apply_fix(before, slot, pattern)
    a, b = engine.compare(rule, after), engine.compare(rule, before)
    if a["parity"]:
        reason = f"replay matches the old platform: {a['same']} of {a['total']} incidents identical"
        return {"accepted": True, "reason": reason, "compare": a}
    if not a["extra"] and not a["missed"] and b["missed"] and a["same"] >= b["same"]:
        reason = "recovers the missed alerts and adds none; grouping still needs one more fix"
        return {"accepted": True, "reason": reason, "compare": a}
    return {
        "accepted": False,
        "reason": f"replay differs: {len(a['missed'])} alert(s) missed, {len(a['extra'])} wrongly added, "
        f"{a['same']} of {a['total']} incidents identical",
        "compare": a,
    }


def suggest(rule: dict, fixes: dict[str, str], visitor: str = "", bad: bool = False) -> dict:
    slot = broken_slot(rule, fixes)
    if slot is None:
        return {"slot": None, "message": "this rule already matches the old platform"}
    policy = engine.build_policy(rule, fixes)
    tried = []
    if bad:
        template = BAD_EXAMPLE["extract" if slot == "extract" else "match"]
        pattern = template.replace("{g}", policy["group_by"][0])
        tried.append({"by": "simulated over-broad suggestion", "pattern": pattern, **evaluate(rule, fixes, slot, pattern)})
    else:
        try:
            reply = llm.chat(SYSTEM, _prompt(rule, policy, slot), visitor, max_tokens=60)
        except llm.LimitReached:
            reply = None
        if reply:
            pattern = clean(reply.text)
            tried.append({"by": llm.source_label(reply), "pattern": pattern, **evaluate(rule, fixes, slot, pattern)})
    if not tried or not tried[-1]["accepted"]:
        pattern = known_good(rule, slot)
        by = "deterministic fallback" if tried else "deterministic fallback (no model answered)"
        tried.append({"by": by, "pattern": pattern, **evaluate(rule, fixes, slot, pattern)})
    for t in tried:
        t.pop("compare", None)
    return {"slot": slot, "attempts": tried}
