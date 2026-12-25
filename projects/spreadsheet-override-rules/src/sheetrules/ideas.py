"""Ask an OpenAI-compatible model for rules the search did not find. Code measures every idea on the history."""
import json
import os
import re

import httpx

from .mine import MIN_CASES, measure, words
from .table import Rule

LARGEST = 1e12

SYSTEM = """You help rebuild a spreadsheet as an app. Some cells of a formula column were typed over by hand.
Find the unwritten rules people followed. Use the comments and the other columns.
Answer with JSON only: {"rules": [{"target": "...", "when": [["column", "is", "value"]], "effect": "set", "value": "..."}]}
target: a formula column. when: one or two conditions; the operator is "is", "from" (at least a number) or "below".
effect: "set" (a fixed value), "times" (a factor on the formula result, 1.08 is 8% higher) or "plus" (an amount).
Use only columns and values you see. At most 5 rules. An empty list is a good answer."""


def facts(table, rules):
    now = table.replay(rules)
    shown = []
    for w in now["wrong"][:40]:
        row = {t: table.kept(t, w["row"]) for t in table.letters}
        shown.append({"row": w["row"], "cells": row, "differs": w["gaps"]})
    return json.dumps({"formula_columns": {t: text for t, (_, text, _) in table.model.items()},
                       "rules_so_far": [words(r) for r in rules], "still_different": shown}, default=str)[:24_000]


def gateway(messages, seconds):
    body = {"messages": messages, "max_tokens": 900, "temperature": 0}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    head = {"user-agent": "spreadsheet-override-rules"}
    if os.environ.get("LLM_API_KEY"):
        head["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", json=body, headers=head,
                   timeout=seconds)
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("model") or "language model"


def read_rules(text):
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    try:
        raw = json.loads(m[0]) if m else {}
    except ValueError:
        return []
    listed = raw.get("rules") if isinstance(raw, dict) else None
    out = []
    for r in listed[:5] if isinstance(listed, list) else []:
        try:
            out.append(rule_of(r))
        except (KeyError, TypeError, ValueError):
            out.append(None)
    return out


def rule_of(raw):
    when = tuple((str(t), str(op), v) for t, op, v in raw["when"])
    if not all(isinstance(v, (str, int, float)) for *_, v in when) or not isinstance(raw["value"], (str, int, float)):
        raise ValueError("A rule holds words and numbers only.")
    if any(isinstance(v, (int, float)) and not abs(v) <= LARGEST for v in (*(v for *_, v in when), raw["value"])):
        raise ValueError("A rule has a number that is too large for a sheet.")
    return Rule(str(raw["target"]), when, str(raw["effect"]), raw["value"])


NOTHING = {"by": None, "kept": [], "refused": []}
NO_MODEL = {**NOTHING, "note": "No model is connected here. The suggestions on this page come from the fixed search."}
NO_ANSWER = {**NOTHING, "note": "The model did not answer. The suggestions on this page come from the fixed search."}


def consult(text, chat=None):
    """What the model proposes and its name, or None when it does not answer."""
    try:
        reply, label = (chat or gateway)([{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
                                         float(os.environ.get("LLM_TIMEOUT", "40")))
        return read_rules(reply), label
    except (httpx.HTTPError, httpx.InvalidURL, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        return None


def judge(table, rules, ideas, label):
    """Run each idea over the history. Only code decides what is shown as a suggestion."""
    kept, refused = [], []
    for rule in ideas:
        if rule is None:
            refused.append("An idea that was not a rule.")
            continue
        try:
            table.check_rules([rule])
        except ValueError as e:
            refused.append(f"{words_or_raw(rule)}: {e}")
            continue
        m = measure(table, rules, rule)
        if len(m["fixes"]) < MIN_CASES or len(m["fixes"]) <= 2 * len(m["breaks"]):
            refused.append(f"{words(rule)}: rows settled {len(m['fixes'])}, rows broken {len(m['breaks'])}.")
        else:
            kept.append({**m, "twins": []})
    return {"by": label, "note": f"{label} had {len(ideas)} ideas. Kept after the replay: {len(kept)}.",
            "kept": kept, "refused": refused}


def words_or_raw(rule):
    try:
        return words(rule)
    except (KeyError, TypeError, ValueError):
        return "An idea"
