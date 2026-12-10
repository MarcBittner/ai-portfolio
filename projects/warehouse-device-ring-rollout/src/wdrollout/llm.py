"""Shared free-LLM gateway client. A missing or offline gateway returns None, so the rules answer."""

import json
import os
import urllib.error
import urllib.request

from . import domain

SYSTEM = ('You diagnose a failed device software rollout. Reply with ONE JSON object only: '
          '{"cause": <one cause id>, "devices": [<1 or 2 device ids copied from the logs>], "why": <under 15 words>}.')


def available() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "") -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 90}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "75"))) as resp:  # noqa: S310 - operator-set gateway URL
            d = json.loads(resp.read().decode())
        if d.get("x_tier", "unknown") == "offline":
            return None
        return {"text": d["choices"][0]["message"]["content"] or "", "tier": d.get("x_tier", ""),
                "label": d.get("x_label") or d.get("model", "")}
    except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError, TimeoutError):
        return None


def json_obj(text: str) -> dict | None:
    start = text.find("{")
    if start < 0:
        return None
    try:
        out, _ = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        return None
    return out if isinstance(out, dict) else None


def prompt(release: dict, failed: list[dict]) -> str:
    causes = "\n".join(f"- {k}: log says '{domain.SIGNATURES[k]}' ({v})" for k, v in domain.CAUSES.items())
    logs = "\n".join(f"device {d['id']} log: {d['log']}" for d in failed[:2])
    return f"Runbook:\n{causes}\nChange in this release: {release['change']}\n{len(failed)} devices failed.\n{logs}\nPick the cause id that matches the error line in the logs."


def diagnose(release_id: str, failed: list[dict], use_model: bool, visitor: str = "") -> dict:
    release = domain.RELEASES[release_id]
    note, rejected = "", None
    if use_model:
        reply = chat(SYSTEM, prompt(release, failed), visitor)
        if reply is None:
            note = "The model did not answer, so the rules answered."
        else:
            answer = json_obj(reply["text"]) or {}
            checks = domain.verify(answer, failed)
            if all(c["ok"] for c in checks):
                return {"source": "model", "label": reply["label"], "tier": reply["tier"], "cause": answer["cause"],
                        "cause_text": domain.CAUSES[answer["cause"]], "devices": answer["devices"],
                        "why": str(answer.get("why", ""))[:300], "checks": checks, "rejected": None, "note": ""}
            rejected = {"label": reply["label"], "text": reply["text"][:400], "checks": checks}
            note = "The model's answer failed the evidence check, so the rules answered."
    answer = domain.rule_diagnosis(failed)
    return {"source": "rules", "label": "log rules", "tier": "-", "cause": answer["cause"],
            "cause_text": domain.CAUSES.get(answer["cause"], "No known cause matches"), "devices": answer["devices"][:3],
            "why": "Matched the error line in each failed device's log.", "checks": domain.verify(answer, failed),
            "rejected": rejected, "note": note}
