"""Read one claim note: deterministic keyword rules, or the shared LLM gateway with every quote checked against the note."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

from . import privacy
from .risk import SIGNAL_RUBRIC, score_claim

TIMEOUT = 60
MAX_ACCEPTED = 6

RULES: dict[str, tuple[str, ...]] = {
    "surgery_planned": ("surgery is planned", "surgery planned", "surgery is scheduled", "surgery scheduled", "surgery recommended"),
    "attorney_involved": ("attorney", "lawyer", "legal representation"),
    "opioid_or_pain_mgmt": ("opioid", "pain clinic", "pain management"),
    "specialist_or_mri": ("mri", "neurologist", "specialist", "emg", "referral"),
    "prior_injury": ("prior injury", "prior claim", "previous injury", "previous claim"),
    "delayed_report": ("missed the first appointment", "did not call", "delayed", "four weeks"),
    "return_to_work": ("return to work", "returned to light duty", "light duty", "back to work", "full return"),
    "non_surgical_expected": ("no surgery", "declined treatment", "not recommended"),
}

SENTENCE = re.compile(r"[^.!?]+[.!?]?")


def normalize(text: str) -> str:
    return " ".join(text.lower().split())


def sentences(note: str) -> list[str]:
    return [s.strip() for s in SENTENCE.findall(note) if s.strip()]


def rules_extract(note: str) -> dict:
    """Match fixed keyword patterns and quote the sentence that matched."""
    accepted: list[dict] = []
    parts = sentences(note)
    for code, keywords in RULES.items():
        for sentence in parts:
            low = normalize(sentence)
            if any(k in low for k in keywords):
                accepted.append({"code": code, "quote": sentence, "source": "rules"})
                break
    return {"accepted": accepted, "rejected": [], "mode_used": "rules"}


def validate_model_reply(raw: str, note_redacted: str) -> tuple[list[dict], list[dict]]:
    """Keep only signals whose code is known and whose quote appears verbatim in the note the model saw."""
    accepted: list[dict] = []
    rejected: list[dict] = []
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return [], [{"code": "", "quote": raw[:120], "reason": "reply was not valid JSON"}]
    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return [], [{"code": "", "quote": raw[:120], "reason": "reply was not valid JSON"}]
    items = payload.get("signals") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return [], [{"code": "", "quote": raw[:120], "reason": "reply had no signals list"}]

    haystack = normalize(note_redacted)
    seen: set[str] = set()
    for item in items[:12]:
        if not isinstance(item, dict):
            rejected.append({"code": "", "quote": str(item)[:120], "reason": "signal was not an object"})
            continue
        code = str(item.get("code", "")).strip()
        quote = str(item.get("quote", "")).strip()
        if code not in SIGNAL_RUBRIC:
            rejected.append({"code": code, "quote": quote, "reason": "unknown signal code"})
            continue
        if code in seen:
            rejected.append({"code": code, "quote": quote, "reason": "duplicate signal code"})
            continue
        if len(normalize(quote)) < 8:
            rejected.append({"code": code, "quote": quote, "reason": "quote too short to check"})
            continue
        if normalize(quote) not in haystack:
            rejected.append({"code": code, "quote": quote, "reason": "quote does not appear verbatim in the note"})
            continue
        seen.add(code)
        accepted.append({"code": code, "quote": quote, "source": "ai"})
        if len(accepted) >= MAX_ACCEPTED:
            break
    return accepted, rejected


def gateway_enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def gateway_chat(system: str, prompt: str, visitor: str, max_tokens: int = 220) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": 0}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json", "x-visitor-id": visitor})
    resp_body = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                resp_body = json.loads(resp.read())
            break
        except urllib.error.HTTPError as e:
            if e.code == 429:
                raise GatewayError("rate_limited", "visitor or gateway quota reached; try again later or use rules only") from e
            if attempt == 0 and e.code >= 500:
                time.sleep(1)
                continue
            raise GatewayError("gateway_error", f"gateway returned HTTP {e.code}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if attempt == 0:
                time.sleep(1)
                continue
            raise GatewayError("unreachable", "model gateway did not answer") from e
    assert resp_body is not None
    content = str(resp_body["choices"][0]["message"]["content"]).strip()
    return content, str(resp_body.get("x_tier", "")), str(resp_body.get("x_label", ""))


class GatewayError(RuntimeError):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


def read_note(claim: dict, mode: str = "auto", visitor: str = "") -> dict:
    """Return accepted signals plus the risk score before and after them. Never blocks on an unknown mode."""
    note_redacted = privacy.redact(str(claim.get("note", "")))
    baseline = score_claim(claim)
    result: dict = {
        "claim_id": claim.get("id"),
        "note_redacted": note_redacted,
        "risk_before": baseline,
        "accepted": [],
        "rejected": [],
        "mode_used": "rules",
        "tier": "rules",
        "tier_label": "Deterministic keyword rules (no model called)",
        "model_note": "",
    }
    use_model = mode != "rules" and gateway_enabled()
    if not use_model:
        result["accepted"] = rules_extract(note_redacted)["accepted"]
        if mode != "rules":
            result["model_note"] = "No model gateway is configured here, so the rules reader ran."
    if use_model:
        codes = ", ".join(SIGNAL_RUBRIC)
        system = (
            "You read one insurance claim intake note and list risk signals. "
            'Reply with JSON only: {"signals":[{"code":"<code>","quote":"<exact words from the note>"}]}. '
            f"Use only these codes: {codes}. Quote 8 or more words-or-characters copied exactly from the note. "
            "If nothing applies, reply {\"signals\":[]}."
        )
        try:
            content, tier, tier_label = gateway_chat(system, f"Claim note:\n{note_redacted}", visitor)
            accepted, rejected = validate_model_reply(content, note_redacted)
            result.update({
                "accepted": accepted,
                "rejected": rejected,
                "mode_used": "ai",
                "tier": tier or "unknown",
                "tier_label": tier_label or tier or "model",
            })
        except GatewayError as e:
            rules = rules_extract(note_redacted)
            result.update({
                "accepted": rules["accepted"],
                "mode_used": "rules",
                "tier": "rules-fallback",
                "tier_label": f"Model unavailable ({e.kind}) - deterministic keyword rules used instead",
                "model_note": str(e),
            })

    result["risk_after"] = score_claim(claim, result["accepted"])
    return result
