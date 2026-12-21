"""Model calls through the shared gateway. The model proposes and phrases; code decides.

Question proposals: kept only when the quote is really in the release scope and the owner is Product or Engineering.
Narration: kept only when every number it states is in the computed facts.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT = 110
OWNERS = ("Product", "Engineering")

QUESTIONS_SYSTEM = (
    "You review a release scope for a QA engineer. Reply with one JSON object only: "
    '{"questions": [{"owner": "Product" or "Engineering", "question": "one question ending in ?", '
    '"quote": exact words copied from the scope}}]}. '
    "Give at most three questions where acceptance criteria are vague, missing, or miss an important edge case. "
    "Do not invent numbers or facts that are not in the scope."
)
NARRATE_SYSTEM = (
    "You write for a QA lead. In at most three short sentences, state how many stories the test budget covers, what is "
    "deferred, and where acceptance criteria need clarification. Use only the facts given. Do not add numbers that are "
    "not in the facts."
)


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


def _call(system: str, prompt: str, visitor: str, max_tokens: int) -> Reply:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Reply("", "offline", "no gateway configured: rule-based result only", False)
    try:
        text, tier, label = _gateway(system, prompt, visitor, max_tokens)
    except urllib.error.HTTPError as exc:
        why = "busy or rate limited" if exc.code == 429 else f"error {exc.code}"
        return Reply("", "offline", f"gateway {why}: rule-based result only", False)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return Reply("", "offline", "gateway unreachable: rule-based result only", False)
    if tier == "offline" or not text:
        return Reply("", "offline", label or "gateway offline tier: rule-based result only", False)
    return Reply(text, tier, label, True)


def parse_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def merge_questions(proposal: dict | None, scope_text: str, existing: list[str]) -> tuple[list[dict], list[dict]]:
    """Keep only model questions whose quote is in the scope, whose owner is allowed and that add something new."""
    accepted: list[dict] = []
    rejected: list[dict] = []
    if not isinstance(proposal, dict):
        return accepted, rejected
    low_text = scope_text.lower()
    seen = {re.sub(r"[^a-z0-9]+", " ", q.lower()).strip() for q in existing}
    for item in (proposal.get("questions") or [])[:5]:
        if not isinstance(item, dict):
            continue
        owner = str(item.get("owner", "")).strip()
        question = str(item.get("question", "")).strip()
        quote = str(item.get("quote", "")).strip()
        qn = re.sub(r"[^a-z0-9]+", " ", question.lower()).strip()
        if owner not in OWNERS:
            rejected.append({"question": question, "why": "owner must be Product or Engineering"})
        elif len(quote) < 4 or quote.lower() not in low_text:
            rejected.append({"question": question, "why": "quoted evidence is not in the scope"})
        elif not question.endswith("?") or len(question) > 220:
            rejected.append({"question": question, "why": "question must be one sentence ending in ? and under 220 characters"})
        elif not (_numbers(question) <= _numbers(quote)):
            rejected.append({"question": question, "why": "question states a number that is not in the quote"})
        elif qn in seen or len(accepted) >= 3:
            if qn in seen:
                rejected.append({"question": question, "why": "already asked by the rule-based plan"})
        else:
            seen.add(qn)
            accepted.append({"owner": owner, "question": question, "quote": quote, "source": "model"})
    return accepted, rejected


def propose_questions(scope_text: str, existing_questions: list[str], visitor: str = "") -> tuple[list[dict], list[dict], Reply]:
    prompt = f"Scope:\n{scope_text}\n\nQuestions already asked:\n" + "\n".join(f"- {q}" for q in existing_questions)
    r = _call(QUESTIONS_SYSTEM, prompt, visitor, 180)
    if not r.ok:
        return [], [], r
    d = parse_json(r.text)
    if d is None:
        return [], [], Reply("", r.tier, f"{r.label}: reply was not valid JSON, rule-based questions only", False)
    accepted, rejected = merge_questions(d, scope_text, existing_questions)
    return accepted, rejected, r


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and _numbers(reply) <= _numbers(facts)


def template(f: dict) -> str:
    if not f["deferred"]:
        return (f"With {f['budget']} test hours the plan covers all {f['total']} stories. "
                f"{f['gap_stories']} of {f['total']} stories have criteria gaps, with {f['questions']} clarification questions for product and engineering.")
    return (f"With {f['budget']} test hours the plan covers {f['covered']} of {f['total']} stories and defers {', '.join(f['deferred'])}. "
            f"Criteria gaps sit in {f['gap_stories']} stories; {f['questions']} clarification questions go to product and engineering.")


def narrate(facts: dict, visitor: str = "") -> Reply:
    fallback = template(facts)
    r = _call(NARRATE_SYSTEM, f"Facts: {json.dumps(facts, sort_keys=True)}", visitor, 90)
    if not r.ok:
        return Reply(fallback, r.tier, r.label, True)
    if not grounded(r.text, json.dumps(facts, sort_keys=True)):
        return Reply(fallback, r.tier, f"{r.label}: reply rejected (stated a number not in the facts), template shown", False)
    return r
