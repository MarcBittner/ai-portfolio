from __future__ import annotations

import json
import re

from rollout_kit import llm
from rollout_kit.scan import FIELDS, OPS, validate_rule

SYSTEM = (
    "Convert the customer's sentence into one JSON policy rule and output only the JSON. Schema: "
    '{"id": "snake_case_name", "action": "block" or "warn", "when": [{"field": F, "op": O, "value": V}]}. '
    "All conditions must hold. Fields: "
    + ", ".join(f"{k} ({v})" for k, v in sorted(FIELDS.items()))
    + ". Operators: " + " ".join(sorted(OPS)) + ". Bool fields take true or false."
)


def keyword_rule(text: str) -> dict | None:
    t = text.lower()
    if re.search(r"copyleft|gpl", t) and re.search(r"ship|distribut|customer", t):
        return {"id": "copyleft_shipped", "action": "warn", "when": [
            {"field": "copyleft", "op": "==", "value": True},
            {"field": "repo_distributed", "op": "==", "value": True}]}
    if "install script" in t and re.search(r"maintainer|taken over|new owner", t):
        return {"id": "install_new_maintainer", "action": "block", "when": [
            {"field": "install_script", "op": "==", "value": True},
            {"field": "maint_changed_days", "op": "<", "value": 30}]}
    m = re.search(r"fewer than ([\d,]+)\s*(?:weekly )?downloads", t)
    if m:
        return {"id": "low_downloads", "action": "warn", "when": [
            {"field": "downloads", "op": "<", "value": int(m.group(1).replace(",", ""))}]}
    return None


def _extract(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def draft(text: str, visitor: str = "") -> dict:
    """Model drafts the rule; code validates it. Anything invalid falls back to the keyword
    mapper, and if that has nothing the visitor edits the JSON by hand."""
    kw = keyword_rule(text)
    fb = json.dumps(kw) if kw else "{}"

    def check(t: str) -> bool:
        d = _extract(t)
        try:
            validate_rule(d)
        except (ValueError, AttributeError, TypeError):
            return False
        return True
    out = llm.chat(SYSTEM, text, fb, visitor=visitor, max_tokens=160, check=check, raw=True)
    rule = _extract(out["text"])
    try:
        rule = validate_rule(rule) if rule else None
        err = ""
    except (ValueError, AttributeError, TypeError) as e:
        rule, err = None, str(e)
    if rule is None and not err:
        err = "no rule could be drafted from that sentence; edit the JSON by hand"
    return {"rule": rule, "error": err, "tier": out["tier"], "label": out["label"]}
