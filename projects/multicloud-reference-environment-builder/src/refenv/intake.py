"""Client brief to service spec. Rules read the text; the model may fill a field the rules missed, but only if the text backs it."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

import yaml

from .spec import CLOUDS, SpecError, parse

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
SYSTEM = ("You read a client brief for a small web service and answer with one JSON object and nothing else. Keys you may use: "
          "name (lowercase-with-dashes), replicas (integer), slo (percent, like 99.9), budget_usd (integer), storage_gb (integer), queue (true or false). "
          "Leave out any key the brief does not state.")
TIMEOUT = 60
MODEL_FIELDS = {"name": str, "replicas": int, "slo": float, "budget_usd": int, "storage_gb": int, "queue": bool}


def _num(word: str) -> int:
    return int(word) if word.isdigit() else WORDS.get(word.lower(), 0)


def by_rules(brief: str) -> dict:
    t = brief
    f: dict = {}
    if m := re.search(r"\b(?:called|named)\s+([A-Za-z][\w-]{2,30})", t):
        f["name"] = re.sub(r"[^a-z0-9-]", "-", m.group(1).lower())
    if m := re.search(r"\b((?:ghcr\.io|docker\.io|[\w.-]+\.[a-z]{2,})/[\w./-]+?)(?::([\w.-]+))?(?=[\s,;)]|$)", t):
        f["image"] = m.group(1)
        if m.group(2):
            f["tag"] = m.group(2)
    if m := re.search(r"\b(\d+|one|two|three|four|five|six)\s+replicas?\b", t, re.I):
        f["replicas"] = _num(m.group(1))
    if m := re.search(r"(99(?:\.\d+)?)\s*%", t):
        f["slo"] = float(m.group(1))
    if m := re.search(r"\$\s?([\d,]+)\s*(?:/|a |per )?\s*(?:month|mo)?", t):
        f["budget_usd"] = int(m.group(1).replace(",", ""))
    if m := re.search(r"(\d+)\s*GB", t, re.I):
        f["storage_gb"] = int(m.group(1))
    if re.search(r"\b(queue|async|background jobs?|worker)\b", t, re.I):
        f["queue"] = True
    if m := re.search(r"port\s+(\d{2,5})", t, re.I):
        f["port"] = int(m.group(1))
    if m := re.search(r"\b([a-z0-9-]+(?:\.[a-z0-9-]+)+\.(?:com|io|dev|app|net|org))\b", t):
        f["host"] = m.group(1)
    named = [c for c in CLOUDS if re.search(rf"\b{'aws|amazon|eks' if c == 'aws' else 'gcp|google cloud|gke' if c == 'gcp' else 'azure|aks'}\b", t, re.I)]
    if re.search(r"\b(all three|three clouds|multi-?cloud|every cloud)\b", t, re.I):
        f["clouds"] = list(CLOUDS)
    elif named:
        f["clouds"] = named
    return f


def _backed(key: str, value, brief: str) -> bool:
    """A model-supplied field counts only if the brief states it."""
    if key == "queue":
        return value is True and bool(re.search(r"queue|async|worker|background", brief, re.I))
    if key == "name":
        return isinstance(value, str) and bool(re.fullmatch(r"[a-z][a-z0-9-]{2,30}", value)) and value.replace("-", " ") in brief.lower().replace("-", " ")
    digits = re.sub(r"[\d,]+(?:\.\d+)?", lambda m: m.group(0).replace(",", ""), brief)
    nums = set(re.findall(r"\d+(?:\.\d+)?", digits)) | {str(v) for w, v in WORDS.items() if re.search(rf"\b{w}\b", brief, re.I)}
    return str(value) in nums or (isinstance(value, float) and str(int(value)) in nums and value == int(value))


def _ask(brief: str, visitor: str) -> tuple[dict, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": brief}], "max_tokens": 90}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    text = body["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", text, re.S)
    return (json.loads(m.group(0)) if m else {}), str(body.get("x_tier", "")), str(body.get("x_label", ""))


def intake(brief: str, visitor: str = "") -> dict:
    if len(brief) > 4000:
        raise SpecError("brief too long")
    fields = by_rules(brief)
    source = dict.fromkeys(fields, "text rule")
    tier, label = "offline", "text rules only (no gateway configured)"
    if os.environ.get("LLM_GATEWAY_URL"):
        try:
            got, tier, label = _ask(brief, visitor)
            if tier == "offline":
                label = label or "gateway offline tier: text rules only"
            else:
                for k, v in got.items():
                    typ = MODEL_FIELDS.get(k)
                    if typ is None or k in fields or isinstance(v, bool) != (typ is bool) or not isinstance(v, typ if typ is not float else (int, float)):
                        continue
                    if _backed(k, v, brief):
                        fields[k], source[k] = (float(v) if k == "slo" else v), "model, confirmed in the brief"
        except urllib.error.HTTPError as exc:
            tier, label = "offline", f"gateway busy or limited (HTTP {exc.code}): text rules only"
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
            tier, label = "offline", "gateway unreachable: text rules only"
    fields.setdefault("name", "client-service")
    fields.setdefault("image", "registry.example.invalid/client/service")
    spec = parse(yaml.safe_dump(fields))
    return {"spec_yaml": yaml.safe_dump(spec.model_dump(exclude_none=True), sort_keys=False), "fields": [{"field": k, "value": fields[k], "source": source.get(k, "default")} for k in fields], "tier": tier, "label": label}
