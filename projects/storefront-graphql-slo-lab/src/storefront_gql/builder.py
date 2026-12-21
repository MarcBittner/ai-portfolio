"""Turns a project description into a starter shopping list.

The model answers when the gateway is reachable; every sku is validated against the catalog. Any failure or malformed reply falls back to keyword rules and the label says so.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from .upstream import CATALOG

GATEWAY = os.environ.get("LLM_GATEWAY_URL", "https://llm-gateway.demo.tanglement.ai").rstrip("/")
SYSTEM = "You build starter shopping lists for home projects. Reply with one JSON object only: " + '{"items": [{"sku": <one of the skus below>, "qty": integer 1-50}]}. Skus: ' + "; ".join(f"{k} = {v[0]}" for k, v in CATALOG.items())

RULES = [
    (re.compile(r"deck|patio|porch|fence", re.I), [("sku-deck-screws", 2), ("sku-pt-board", 16), ("sku-joist-hanger", 12), ("sku-post-base", 4), ("sku-stain", 2)]),
    (re.compile(r"paint|bedroom|living room|wall|trim", re.I), [("sku-paint-white", 3), ("sku-roller", 2), ("sku-tape", 4), ("sku-drop-cloth", 2)]),
    (re.compile(r"faucet|sink|kitchen|plumb|leak", re.I), [("sku-faucet", 1), ("sku-supply-line", 2), ("sku-plumber-tape", 2)]),
    (re.compile(r"shelf|shelves|garage|drill|assemble", re.I), [("sku-drill", 1), ("sku-bit-set", 1), ("sku-deck-screws", 1)]),
]


def rule_list(text: str) -> list[dict]:
    picked: dict[str, int] = {}
    for rx, items in RULES:
        if rx.search(text):
            for sku, qty in items:
                picked[sku] = max(picked.get(sku, 0), qty)
    return [{"sku": s, "qty": q} for s, q in picked.items()]


def valid(d: object) -> list[dict] | None:
    if not isinstance(d, dict) or not isinstance(d.get("items"), list):
        return None
    out: dict[str, int] = {}
    for it in d["items"][:12]:
        if not isinstance(it, dict) or it.get("sku") not in CATALOG:
            continue
        try:
            q = int(it.get("qty", 1))
        except (TypeError, ValueError):
            continue
        out[it["sku"]] = max(1, min(50, q))
    return [{"sku": s, "qty": q} for s, q in out.items()] or None


def extract(text: str) -> list[dict] | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return valid(json.loads(m.group(0)))
    except ValueError:
        return None


def call_gateway(text: str, visitor: str = "", timeout: float = 20) -> tuple[str, str]:
    req = urllib.request.Request(GATEWAY + "/v1/chat/completions", data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text[:400]}], "max_tokens": 160}).encode(), headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", timeout))) as r:  # noqa: S310
        d = json.loads(r.read())
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise OSError("gateway answered from its offline tier")
    return d["choices"][0]["message"]["content"], f"model ({d.get('x_label') or tier})"


def build(text: str, visitor: str = "", use_model: bool = True, caller=call_gateway) -> dict:
    text = text.strip()[:400]
    if not use_model:
        return {"items": rule_list(text), "source": "keyword rules (model list builder not rolled out to this user)"}
    try:
        raw, label = caller(text, visitor)
        parsed = extract(raw)
        if parsed:
            return {"items": parsed, "source": label}
        return {"items": rule_list(text), "source": "keyword rules (model reply was not valid)"}
    except (urllib.error.URLError, OSError, KeyError, ValueError):
        return {"items": rule_list(text), "source": "keyword rules (model unavailable)"}
