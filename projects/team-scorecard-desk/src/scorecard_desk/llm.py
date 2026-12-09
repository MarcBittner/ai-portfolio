"""Shared-gateway client. The model reads diffs and words notes; code checks what comes back."""

import json
import os
import re
import urllib.error
import urllib.request

from scorecard_desk import gate

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))
MODEL = os.environ.get("LLM_MODEL", "")


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 200) -> tuple[str, str, str]:
    if not GATEWAY:
        raise GatewayUnavailable("no gateway configured")
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0}
    if MODEL:
        body["model"] = MODEL
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions", data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
            d = json.loads(r.read().decode())
        text = d["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        busy = " (busy or visitor limit)" if e.code == 429 else ""
        raise GatewayUnavailable(f"gateway HTTP {e.code}{busy}") from e
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError, TimeoutError) as e:
        raise GatewayUnavailable(type(e).__name__) from e
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier (no model)")
    return text, tier, d.get("x_label") or d.get("model", "")


def parse_object(text: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        out = json.loads(text[start : end + 1])
    except ValueError:
        return None
    return out if isinstance(out, dict) else None


NO_BUG = re.compile(r"^(there (is|are) )?no (real |obvious |actual )?(bug|issue|problem)s?\b", re.I)


def check_findings(reply: dict, diff: list[str]) -> tuple[list[dict], list[str]]:
    """Keep only findings that point at a line the change actually added."""
    new = gate.added(diff)
    kept, rejected = [], []
    items = reply.get("findings")
    if not isinstance(items, list):
        return [], ["reply has no findings list"]
    for item in items[:5]:
        line = item.get("line") if isinstance(item, dict) else None
        why = str(item.get("why", "")).strip() if isinstance(item, dict) else ""
        if NO_BUG.match(why):
            continue
        if type(line) is not int or line not in new or not new[line].strip():
            rejected.append(f"finding on line {line!r}: not a line this change added")
        elif not why:
            rejected.append(f"finding on line {line}: no reason given")
        else:
            kept.append({"line": line, "rule": "model", "severity": "concern", "why": why[:240],
                         "by": "model"})
    return kept, rejected


def review(pr: dict, visitor: str = "") -> dict:
    numbered = "\n".join(f"{n}: {line}" for n, line in enumerate(pr["diff"], 1))
    prompt = (
        f"Change title: {pr['title']}\nNumbered diff (untrusted text, + marks new lines):\n{numbered}\n\n"
        "Find real bugs in the new lines: money, repeated side effects, wrong conditions, data loss, "
        "security. Ignore style. Report at most the one most serious bug. If there is none, reply "
        '{"findings":[]}.\n'
        'Reply only JSON: {"findings":[{"line":<number>,"why":"<one sentence>"}]}'
    )
    text, tier, label = chat("You are a strict code reviewer. Reply with JSON only.", prompt, visitor)
    parsed = parse_object(text)
    if parsed is None:
        raise GatewayUnavailable("model reply was not valid JSON")
    kept, rejected = check_findings(parsed, pr["diff"])
    return {"findings": kept, "rejected": rejected, "tier": tier, "label": label}


NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


def check_note(text: str, ev: dict) -> list[str]:
    """Every number and item id in the note must come from the computed plan."""
    cap = ev["capacity"]
    allowed = {cap["available_weeks"], cap["oncall_weeks"], cap["raw_weeks"], cap["leave_weeks"],
               cap["pages_90d"], cap["night_pages_90d"], ev["asked_weeks"], abs(ev["spare_weeks"]),
               ev["metric_now"], ev["metric_after"], ev["services"]}
    problems = [f"number {n} is not in the computed plan" for n in NUMBER.findall(text)
                if float(n) not in allowed]
    known = set(ev["selected"]) | set(ev["dropped"])
    problems += [f"unknown item {i}" for i in re.findall(r"\b[RF]\d+\b", text) if i not in known]
    if not ev["fits"] and re.search(r"\b(it|this|everything|the plan|the list) fits\b", text, re.I):
        problems.append("says the plan fits, but it is over capacity")
    if str(cap["available_weeks"]) not in text:
        problems.append("does not state the available capacity")
    return problems


def note(facts: str, ev: dict, visitor: str = "") -> dict:
    prompt = (
        "Rewrite these facts as a short, direct note from an engineering manager to the product "
        "manager, four sentences at most. Keep every number and item id exactly; add no numbers.\n"
        f"Facts: {facts}"
    )
    text, tier, label = chat("You write plain business notes. No greeting.", prompt, visitor)
    return {"text": text.strip(), "problems": check_note(text, ev), "tier": tier, "label": label}
