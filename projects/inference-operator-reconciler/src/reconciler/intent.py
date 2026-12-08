"""Plain-English request to InferenceService spec. The model drafts, rules extract what the text states, code rejects disagreement."""

from __future__ import annotations

import json
import re

from . import cluster as cl
from . import llm, reconcile, sizing

SYSTEM = (
    "You turn a request into one JSON object and output nothing else. Keys: model, tenant, replicas, maxModelLen, expectedConcurrency. "
    f"model is one of {sorted(sizing.MODELS)}. tenant is one of {sorted(cl.TENANT_QUOTA)}. "
    "Numbers are integers; maxModelLen is in tokens (8k = 8192)."
)

TENANT_WORDS = {"search": "search", "support": "support", "research": "research", "ads": "ads", "advert": "ads", "customer": "support", "help desk": "support"}
MODEL_WORDS = [("70b", "llama-3.1-70b"), ("mixtral", "mixtral-8x7b"), ("32b", "qwen2.5-32b"), ("8b", "llama-3.1-8b")]


def rules(text: str) -> dict:
    t = text.lower()
    out: dict = {}
    for w, m in MODEL_WORDS:
        if w in t:
            out["model"] = m
            break
    for w, tn in TENANT_WORDS.items():
        if re.search(rf"\b{w}", t):
            out["tenant"] = tn
            break
    if m := re.search(r"(\d+)\s*k\b[^.,;]*?(?:context|tokens)|(?:context|window)[^.,;\d]*?(\d+)\s*k\b", t):
        out["maxModelLen"] = int(m.group(1) or m.group(2)) * 1024
    if m := re.search(r"(\d+)\s*(?:concurrent|simultaneous|parallel)", t):
        out["expectedConcurrency"] = int(m.group(1))
    if m := re.search(r"(\d+)\s*replicas?", t):
        out["replicas"] = int(m.group(1))
    if "fp8" in t:
        out["quantization"] = "fp8"
    return out


def _json(text: str) -> dict | None:
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        d = json.loads(text[a:b + 1])
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def finish(partial: dict) -> dict:
    spec = {**reconcile.DEFAULTS, **partial}
    spec.setdefault("model", "llama-3.1-8b")
    spec.setdefault("tenant", "support")
    spec["avgContextTokens"] = spec.get("avgContextTokens") or min(4000, spec["maxModelLen"] // 2)
    spec["name"] = f"{spec['tenant']}-{spec['model'].replace('llama-3.1-', 'llama').replace('qwen2.5-', 'qwen').replace('-8x7b', '')}"
    return reconcile.normalise(spec)


def draft(text: str, visitor: str = "", timeout: float = 45) -> dict:
    stated = rules(text)
    ans = llm.chat(SYSTEM, text, visitor=visitor, max_tokens=60, timeout=timeout)
    source = dict(used="rules", tier=ans.tier, label=ans.label, model=ans.model, latency_ms=ans.latency_ms, rejected="")
    chosen = dict(stated)
    d = _json(ans.text) if ans.text else None
    if ans.error or not ans.text:
        source["rejected"] = ans.error or "no model answer"
    elif d is None:
        source["rejected"] = "model did not return a JSON object"
    else:
        keys = ("model", "tenant", "replicas", "maxModelLen", "expectedConcurrency")
        cand = {k: d[k] for k in keys if k in d}
        clash = [k for k in stated if k in cand and cand[k] != stated[k]]
        errs = reconcile.validate(finish(cand))
        if clash:
            source["rejected"] = "model disagreed with the request text on " + ", ".join(clash)
        elif errs:
            source["rejected"] = "model output failed validation: " + errs[0]
        else:
            chosen = {**cand, **stated}
            source["used"] = "model"
    spec = finish(chosen)
    return dict(spec=spec, source=source, stated=stated, errors=reconcile.validate(spec))
