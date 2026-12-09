"""The analyst note comes from a real model through the shared gateway. Numbers in the note must come from the evidence;
otherwise the built-in template is shown and the label says so."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

TIMEOUT = 110
SYSTEM = ("You are an analyst on a research team. In at most two short sentences say whether the evidence supports the claim and why. "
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


def facts(claim: dict) -> dict:
    ev, rv = claim["evidence"], claim["review"]
    return {"claim": claim["text"], "agent": claim["agent"], "claimed_gain": ev["delta"], "seeds_used": len(ev["seeds"]),
            "fresh_seeds": len(rv["seeds"]), "replicated_gain": rv["delta"], "ci_low": rv["ci_low"], "ci_high": rv["ci_high"],
            "verdict": claim["verdict"]}


def template(f: dict) -> str:
    if f["verdict"] == "verified":
        return (f"The gain replicated on {f['fresh_seeds']} fresh seeds: {f['replicated_gain']} with an interval of "
                f"{f['ci_low']} to {f['ci_high']} that stays above zero, so the claim stands.")
    return (f"The claimed gain of {f['claimed_gain']} came from {f['seeds_used']} seed(s). On {f['fresh_seeds']} fresh seeds it was "
            f"{f['replicated_gain']} with an interval of {f['ci_low']} to {f['ci_high']} that includes zero or goes below it, so the claim is rejected.")


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text.replace("-", "")))


def grounded(reply: str, fact_text: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 500 and _numbers(reply) <= _numbers(fact_text)


def consistent(reply: str, verdict: str) -> bool:
    negative = bool(re.search(r"\b(not|no|reject\w*|fail\w*|does ?n.t|unsupported)\b", reply, re.I))
    return negative if verdict == "rejected" else not negative


def analyst_note(claim: dict, visitor: str = "") -> Reply:
    f = facts(claim)
    fallback = template(f)
    fact_text = json.dumps(f, sort_keys=True)
    r = call(SYSTEM, f"Facts: {fact_text}", visitor, 90)
    if not r.ok:
        return Reply(fallback, r.tier, r.label, False)
    if not grounded(r.text, fact_text):
        return Reply(fallback, r.tier, f"{r.label}: reply rejected (stated a number not in the evidence), template shown", False)
    if not consistent(r.text, claim["verdict"]):
        return Reply(fallback, r.tier, f"{r.label}: reply rejected (contradicts the reviewer's verdict), template shown", False)
    return r
