"""Pure routing: policy gate, eligibility, ranking. No I/O, so a logged decision can be replayed."""

from __future__ import annotations

import re

SECRET = re.compile(r"\b(sk|pk|ghp|xox[bp])[-_][-_A-Za-z0-9]{16,}")
PREVIEW_KEYS = {"pk-partner-preview"}
SORTS = ("balanced", "price", "latency", "quality")
EST_OUT_TOKENS = 100


def key_role(api_key: str) -> str:
    return "preview" if api_key in PREVIEW_KEYS else "public"


def est_cost(ep: dict, in_tok: int) -> float:
    return (in_tok * ep["price_in"] + EST_OUT_TOKENS * ep["price_out"]) / 1e6


def _norm(vals: list[float], v: float, invert: bool) -> float:
    lo, hi = min(vals), max(vals)
    x = 0.0 if hi == lo else (v - lo) / (hi - lo)
    return 1 - x if invert else x


def rank(inputs: dict, snapshot: list[dict]) -> dict:
    """Returns {policy: {allowed, rule, detail}, candidates: [...]} deterministically."""
    model, in_tok = inputs["model"], inputs["in_tok"]
    if inputs["secret"]:
        return {"policy": {"allowed": False, "rule": "no-secrets-in-prompt",
                           "detail": "prompt contains an API-key-shaped string; blocked before any provider call"},
                "candidates": []}
    serving = [e for e in snapshot if model in e["models"]]
    embargoed = any(model in e["embargo"] for e in serving)
    if embargoed and inputs["role"] != "preview":
        return {"policy": {"allowed": False, "rule": "embargo-preview-only",
                           "detail": f"{model} is under launch embargo; only preview keys may call it"},
                "candidates": []}
    cands = []
    for e in serving:
        why = None
        if e["state"] != "live":
            why = f"endpoint is {e['state']}"
        elif inputs["tools"] and not e["caps"].get("tools"):
            why = "no tool calling"
        elif inputs["zdr"] and not e["zdr"]:
            why = "not zero-data-retention"
        elif e["ctx"] < in_tok:
            why = f"context window {e['ctx']} < prompt {in_tok}"
        cands.append({"name": e["name"], "excluded": why, "est_cost": round(est_cost(e, in_tok), 8),
                      "latency_ms": e["latency_ms"], "quality": e["quality"],
                      "price_out": e["price_out"], "score": None})
    ok = [c for c in cands if not c["excluded"]]
    if not ok:
        return {"policy": {"allowed": False, "rule": "no-eligible-endpoint",
                           "detail": "; ".join(f"{c['name']}: {c['excluded']}" for c in cands)
                           or f"no endpoint serves {model}"},
                "candidates": cands}
    costs, lats, quals = ([c[k] for c in ok] for k in ("est_cost", "latency_ms", "quality"))
    for c in ok:
        nc, nl, nq = (_norm(costs, c["est_cost"], True), _norm(lats, c["latency_ms"], True),
                      _norm(quals, c["quality"], False))
        c["score"] = round({"price": nc, "latency": nl, "quality": nq}.get(
            inputs["sort"], 0.4 * nq + 0.3 * nl + 0.3 * nc), 4)
    ok.sort(key=lambda c: (-c["score"], c["name"]))
    rest = [c for c in cands if c["excluded"]]
    return {"policy": {"allowed": True, "rule": None, "detail": "ok"}, "candidates": ok + rest}
