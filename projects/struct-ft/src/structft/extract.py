"""Schema-constrained extraction with a validate -> targeted-repair loop."""

import json
import re

from structft import llm
from structft.schemas import SCHEMAS, validate

MAX_ROUNDS = 3
MAX_TEXT = 8000

SYSTEM = ("You extract structured data. Reply with one JSON object only, no prose, no "
          "markdown fences. It must satisfy the JSON Schema given by the user.")


def task_prompt(kind: str, text: str) -> str:
    schema = json.dumps(SCHEMAS[kind], separators=(",", ":"))
    return f"JSON Schema:\n{schema}\n\nDocument:\n{text}\n\nReturn the JSON object."


def repair_prompt(errors: list[dict]) -> str:
    lines = [f"- {e['path'] or '(root)'}: {e['message']}" for e in errors]
    return ("Your JSON failed validation. Fix ONLY these problems and return the full "
            "corrected JSON object, nothing else:\n" + "\n".join(lines))


def parse_json(raw: str):
    s = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", s, re.S)
    if fence:
        s = fence[1].strip()
    if not s.startswith("{") and "{" in s:
        s = s[s.index("{"): s.rindex("}") + 1] if "}" in s else s
    return json.loads(s)


def extract(kind: str, text: str, provider: str | None = "auto",
            max_rounds: int = MAX_ROUNDS) -> dict:
    """max_rounds=0 disables repair. Each round re-sends only the validator's errors."""
    if kind not in SCHEMAS:
        raise ValueError(f"unknown kind: {kind}")
    max_rounds = max(0, min(max_rounds, MAX_ROUNDS))
    messages = [{"role": "user", "content": task_prompt(kind, text)}]
    attempts: list[dict] = []
    obj, errors, prev = None, [], None
    for rnd in range(max_rounds + 1):
        comp = llm.complete(llm.Request(SYSTEM, messages, kind, text, prev, errors), provider)
        try:
            obj = parse_json(comp.text)
            if not isinstance(obj, dict):
                raise ValueError("top-level value is not an object")
            errors = validate(kind, obj, text)
        except ValueError as exc:
            obj, errors = None, [{"path": "", "keyword": "json",
                                  "message": f"not valid JSON: {str(exc)[:80]}"}]
        attempts.append({
            "round": rnd, "valid": not errors, "errors": errors, "output": obj,
            "provider": comp.provider, "model": comp.model, "tokens_in": comp.tokens_in,
            "tokens_out": comp.tokens_out, "latency_ms": comp.latency_ms,
            "cost_usd": comp.cost_usd, "fallbacks": comp.fallbacks,
        })
        if not errors:
            break
        prev = obj if obj is not None else prev
        messages = [*messages, {"role": "assistant", "content": comp.text},
                    {"role": "user", "content": repair_prompt(errors)}]
        if prev is None:
            prev = {}
    last = attempts[-1]
    return {
        "kind": kind, "valid": last["valid"], "repair_rounds": len(attempts) - 1,
        "first_try_valid": attempts[0]["valid"], "output": last["output"],
        "attempts": attempts, "provider": last["provider"], "model": last["model"],
        "tokens_in": sum(a["tokens_in"] for a in attempts),
        "tokens_out": sum(a["tokens_out"] for a in attempts),
        "cost_usd": round(sum(a["cost_usd"] for a in attempts), 6),
        "latency_ms": sum(a["latency_ms"] for a in attempts),
    }
