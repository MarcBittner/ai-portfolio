"""Free text to a ServiceSpec. The rules parser is the default and needs no model.

A model may read the description when LLM_GATEWAY_URL is set and the visitor asks for it. Its
output goes through the same normalisation as the rules parser, so it can only choose fields,
never write a file.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request

from odeko_paved_road.presets import PRESETS

LANGS = {"go": ("go", "golang"), "node": ("node", "nodejs", "typescript", "javascript"),
         "python": ("python", "fastapi", "flask")}
_KEYS = {
    "order-sync": ("order", "mobile"),
    "supplier-catalog": ("supplier", "catalog", "wholesale"),
    "delivery-routes": ("route", "delivery"),
}
SYSTEM = ("Read a developer's description of a service. Return ONLY a JSON object with keys: "
          "name (kebab-case), language (go|node|python), http (bool), db (bool), queue (bool), "
          "cache (bool), objective (number, percent availability).")


def _has(text: str, words: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(w)}\b", text) for w in words)


def _slug(text: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9-]+", "-", text.lower())).strip("-")[:40]


def normalize(raw: dict, *, hpa_max: int = 3) -> dict:
    lang = str(raw.get("language") or "python").lower()
    lang = next((k for k, v in LANGS.items() if lang in v or lang == k), "python")
    try:
        objective = float(raw.get("objective", 99.9))
    except (TypeError, ValueError):
        objective = 99.9
    if not 90.0 <= objective < 100.0:
        objective = 99.9
    preset = PRESETS.get(str(raw.get("name")), {})
    return {
        "name": _slug(str(raw.get("name") or "")) or "new-service",
        "language": lang,
        "http": bool(raw.get("http", True)),
        "db": bool(raw.get("db", False)),
        "queue": bool(raw.get("queue", False)),
        "cache": bool(raw.get("cache", False)),
        "objective": objective,
        "p95_ms": 300,
        "port": 8080,
        "region": "us-east-1",
        "hpa_min": 2,
        "hpa_max": max(2, min(20, int(hpa_max))),
        "peak_rps": int(raw.get("peak_rps") or preset.get("peak_rps", 240)),
        "pod_rps": int(raw.get("pod_rps") or preset.get("pod_rps", 50)),
    }


def rules_parse(description: str) -> dict:
    text = description.lower()
    preset = next((p for p, ks in _KEYS.items() if _has(text, ks)), None)
    base = dict(PRESETS[preset]) if preset else {}
    name = base.get("name")
    m = re.search(r"(?:called|named)\s+[\"']?([a-z0-9][a-z0-9-]{1,38})", text) or re.search(
        r"\b([a-z0-9]+(?:-[a-z0-9]+)+)\s+(?:service|api|worker)\b", text)
    if m:
        name = m.group(1)
    lang = next((k for k, v in LANGS.items() if _has(text, v)), base.get("language", "python"))
    worker = _has(text, ("worker", "cron", "batch", "consumer", "job"))
    http = not worker or _has(text, ("api", "http", "endpoint"))
    obj = re.search(r"(\d{2,3}(?:\.\d+)?)\s*%", text)
    return normalize({
        "name": name or "new-service",
        "language": lang,
        "http": http,
        "db": _has(text, ("postgres", "database", "db", "rds", "sql")) or base.get("db", False),
        "queue": _has(text, ("sqs", "queue", "events", "event")) or base.get("queue", False),
        "cache": _has(text, ("redis", "cache", "cached")) or base.get("cache", False),
        "objective": obj.group(1) if obj else 99.9,
    })


def model_parse(description: str, visitor: str = "") -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": description}],
                         "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as r:  # noqa: S310
            body = json.loads(r.read())
        if body.get("x_tier") in ("fallback", "offline"):
            return None
        m = re.search(r"\{.*\}", body["choices"][0]["message"]["content"], re.DOTALL)
        return normalize(json.loads(m.group(0))) if m else None
    except Exception:
        return None


def parse(description: str, *, use_model: bool = False, visitor: str = "") -> tuple[dict, dict]:
    if use_model:
        spec = model_parse(description, visitor)
        if spec:
            return spec, {"parser": "model parser", "model_call": True}
    return rules_parse(description), {"parser": "Rules engine (no model)", "model_call": False}
