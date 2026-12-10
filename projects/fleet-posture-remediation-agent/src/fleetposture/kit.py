"""Shared free-LLM gateway client and the propose / verify loop. A missing or offline gateway
returns None so every caller has a deterministic path."""

import json
import os
import re
import urllib.error
import urllib.request

from . import domain


def available() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, max_tokens: int = 220, visitor: str = "") -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(  # noqa: S310 - operator-set gateway URL
            req, timeout=float(os.environ.get("LLM_TIMEOUT", "60"))
        ) as resp:
            d = json.loads(resp.read().decode())
        if d.get("x_tier", "unknown") == "offline":
            return None
        return {"text": d["choices"][0]["message"]["content"] or "", "tier": d.get("x_tier", ""),
                "label": d.get("x_label") or d.get("model", "")}
    except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError, TimeoutError):
        return None


def json_obj(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        # small models often leave finding ids unquoted
        out = json.loads(re.sub(r"(?<=[\[,])\s*(F\d+)\s*(?=[,\]])", r'"\1"', m.group(0)))
    except ValueError:
        return None
    return out if isinstance(out, dict) else None


def judge(inp: dict, prop: dict) -> dict:
    before = domain.analyze(inp)
    checks = domain.validate(inp, prop)
    after = domain.analyze(domain.apply(inp, prop))
    ok = all(c["ok"] for c in checks)
    return {"inp": inp, "proposal": prop, "checks": checks, "before": before, "after": after,
            "verdict": "passed" if ok else "blocked", "artifact": domain.render(inp, prop) if ok else ""}


def propose(inp: dict, use_model: bool, visitor: str = "") -> dict:
    analysis = domain.analyze(inp)
    note, feedback, tries = "", "", 0
    if use_model and available():
        for _ in range(2):
            tries += 1
            system, user = domain.prompt(inp, analysis, feedback)
            reply = chat(system, user, visitor=visitor)
            if reply is None:
                note = "The model gateway did not answer; the rule planner answered instead."
                break
            prop = domain.parse(json_obj(reply["text"]) or {}, inp)
            if prop is None:
                feedback = "Your last answer was not valid JSON with the required keys."
                note = "The model's answer could not be read; the rule planner answered instead."
                continue
            res = judge(inp, prop)
            if res["verdict"] == "passed" or tries == 2:
                return {**res, "source": "model", "tier": reply["tier"], "label": reply["label"],
                        "tries": tries, "note": "" if res["verdict"] == "passed" else
                        "The model's change was blocked; it is shown so you can see why."}
            feedback = "Blocked: " + "; ".join(c["detail"] for c in res["checks"] if not c["ok"])
    elif use_model:
        note = "No model gateway is configured; the rule planner answered."
    res = judge(inp, domain.rule_proposal(inp))
    return {**res, "source": "rules", "tier": "-", "label": "rule planner", "tries": tries,
            "note": note}
