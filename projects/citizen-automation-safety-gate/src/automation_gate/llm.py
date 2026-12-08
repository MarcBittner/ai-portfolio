"""Shared-gateway client. The model explains and proposes; code decides whether either is accepted."""

import json
import os
import re
import time
import urllib.error
import urllib.request

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "90"))


BUSY_RETRIES = 4


def _busy(e) -> bool:
    try:
        return json.loads(e.read().decode()).get("error", {}).get("limit") == "busy"
    except ValueError:
        return False


class GatewayUnavailable(Exception):
    pass


def chat(system: str, prompt: str, max_tokens: int, visitor: str = "") -> tuple[str, str, str]:
    if not GATEWAY:
        raise GatewayUnavailable("no gateway configured")
    req = urllib.request.Request(
        GATEWAY + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    d = None
    for attempt in range(BUSY_RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 - operator-set URL
                d = json.loads(r.read().decode())
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < BUSY_RETRIES and _busy(e):
                time.sleep(min(float(e.headers.get("Retry-After", 10)), 10))
                continue
            raise GatewayUnavailable(
                f"gateway HTTP {e.code}" + (" (busy or visitor limit)" if e.code == 429 else "")) from e
        except (urllib.error.URLError, OSError, ValueError, TimeoutError) as e:
            raise GatewayUnavailable(type(e).__name__) from e
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise GatewayUnavailable("gateway answered from its offline tier (no model)")
    return d["choices"][0]["message"]["content"], tier, d.get("x_label") or d.get("model", "")


def parse_object(text: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        obj = json.loads(text[start : end + 1])
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def extract_code(text: str) -> str:
    m = re.search(r"```(?:python)?\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() + "\n"


def findings_text(findings: list[dict]) -> str:
    return "\n".join(f"- {f['rule']} (line {f['line']}): {f['message']}" for f in findings) or "- none"


def explain_prompt(request: str, verdict: str, findings: list[dict], obs: dict | None) -> str:
    facts = ""
    if obs:
        s, p = obs["sms"], obs["payments"]
        facts = (f"\nRehearsal: {s['messages']} messages, {s['duplicates']} repeats, "
                 f"{s['in_quiet_hours']} at night, {p['double_paid_payees']} double payments.")
    return (
        f"A colleague asked an AI for this automation: \"{request}\"\n"
        f"The safety review verdict is {verdict}. This verdict is final; do not change it.\n"
        f"Findings:\n{findings_text(findings)}{facts}\n"
        "Explain to a non-engineer in plain words. Use only the numbers above. Reply as "
        '{"summary": "<two sentences>", "next_step": "<one sentence>"}'
    )


def fix_prompt(code: str, findings: list[dict]) -> str:
    return (
        "Fix this Python automation so that it passes a safety review. Keep the same job and the "
        "same function signature. Use only crm, sms, email and payments calls; no imports of "
        "network or system libraries; no secrets in the code. Reply with the corrected code only.\n"
        f"Findings:\n{findings_text(findings)}\nCode:\n{code}"
    )
