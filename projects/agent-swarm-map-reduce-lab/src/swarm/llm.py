"""Real model calls through the shared gateway. The model gives an advisory vote on disputed findings and phrases the summary;
the rule engine stays the ground truth and a summary that states a number not in the computed facts is replaced by a template."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from .policy import RULE_TEXT, Rec, Violation

TIMEOUT = 110
ADJ_SYSTEM = f"You audit one expense line against this policy. {RULE_TEXT} Reply with VIOLATION or OK, then one short reason."
NARRATE_SYSTEM = ("You write for a research lead. In at most two short sentences say which strategy found the violations best and why. "
                  "Use only the facts given. Do not add numbers that are not in the facts.")


@dataclass
class Reply:
    text: str
    tier: str
    label: str
    ok: bool


def _gateway(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                              "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def call(system: str, prompt: str, visitor: str, max_tokens: int) -> Reply:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Reply("", "offline", "no gateway configured: no model answered", False)
    try:
        text, tier, label = _gateway(system, prompt, visitor, max_tokens)
    except urllib.error.HTTPError as exc:
        why = "busy or rate limited" if exc.code == 429 else f"error {exc.code}"
        return Reply("", "offline", f"gateway {why}: no model answered", False)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Reply("", "offline", "gateway unreachable: no model answered", False)
    if tier == "offline" or not text:
        return Reply("", "offline", label or "gateway offline tier: no model answered", False)
    return Reply(text, tier, label, True)


def adjudication_prompt(rec: Rec, by_id: dict[str, Rec], truth: dict[str, Violation]) -> str:
    v = truth.get(rec.id)
    related = [by_id[e] for e in (v.evidence if v else ()) if e != rec.id]
    lines = [f"Line: {rec.line()}"]
    lines += [f"Related line: {r.line()}" for r in related[:2]]
    return "\n".join(lines)


def parse_verdict(text: str) -> bool | None:
    m = re.match(r"\W*(VIOLATION|OK)\b", text.strip(), re.I)
    return None if not m else m.group(1).upper() == "VIOLATION"


def pick_disputed(votes: dict[str, int], truth: dict[str, Violation], k: int = 3) -> list[str]:
    single = [r for r, n in votes.items() if n == 1]
    true_ones = [r for r in single if r in truth]
    false_ones = [r for r in single if r not in truth]
    picked = (true_ones[:2] + false_ones[:1]) if false_ones else true_ones[:k]
    return (picked + [r for r in single if r not in picked])[:k]


def adjudicate(rec_ids: list[str], by_id: dict[str, Rec], truth: dict[str, Violation], visitor: str = "") -> dict:
    rows, tier, label = [], "", ""
    for rid in rec_ids:
        r = call(ADJ_SYSTEM, adjudication_prompt(by_id[rid], by_id, truth), visitor, 40)
        tier, label = r.tier, r.label
        verdict = parse_verdict(r.text) if r.ok else None
        rows.append({"id": rid, "line": by_id[rid].line(), "model_text": r.text, "model_says_violation": verdict,
                     "rule_engine_says_violation": rid in truth, "agrees": None if verdict is None else verdict == (rid in truth)})
    answered = [x for x in rows if x["agrees"] is not None]
    return {"rows": rows, "tier": tier or "offline", "label": label, "answered": len(answered),
            "agreed": sum(1 for x in answered if x["agrees"])}


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 500 and _numbers(reply) <= _numbers(facts)


def template(f: dict) -> str:
    return (f"{f['best']} had the best F1 ({f['best_f1']}) at {f['best_cost']} dollars; {f['worst']} had the lowest ({f['worst_f1']}). "
            f"Sharding by employee keeps related lines together, which is what raises recall.")


def narrate(facts: dict, visitor: str = "") -> Reply:
    fallback = template(facts)
    r = call(NARRATE_SYSTEM, f"Facts: {json.dumps(facts, sort_keys=True)}", visitor, 80)
    if not r.ok:
        return Reply(fallback, r.tier, r.label, False)
    if not grounded(r.text, json.dumps(facts, sort_keys=True)):
        return Reply(fallback, r.tier, f"{r.label}: reply rejected (stated a number not in the facts), template shown", False)
    return r
