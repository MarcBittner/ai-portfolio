"""Deterministic stand-in for the API: replays a request against a recorded audio sample.

The first failing check names the cause. Fixes are patches to the request; a fix counts only
when the same replay then comes back clean.
"""

from .data import BASE, KEEPALIVE_MAX_S, PLANS, RAW_ENCODINGS, RETIRED_MODELS, SAMPLES

CAUSES = ("scope_missing", "model_retired", "concurrency_limit", "sample_rate_missing", "sample_rate_mismatch",
          "language_mismatch", "keepalive_missing", "latency_config")


def _result(cause, status, message, first_word_ms=None):
    return {"ok": cause is None, "cause": cause, "status": status, "message": message, "first_word_ms": first_word_ms}


def run(request: dict, sample_id: str, plan: str = "growth") -> dict:
    r = {**BASE, **request}
    s = SAMPLES[sample_id]
    stream = r["endpoint"] == "stream"
    if "stt" not in r["key_scopes"]:
        return _result("scope_missing", 403, "The key has no speech-to-text scope.")
    if r["model"] in RETIRED_MODELS:
        return _result("model_retired", 410, f"Model {r['model']} is retired.")
    limit = PLANS[plan]
    peak, cap = r["observed_peak"], r["client_max_concurrency"]
    if peak and peak > limit and not (cap and cap <= limit):
        return _result("concurrency_limit", 429, f"{peak} concurrent streams against a limit of {limit}.")
    if r["encoding"] in RAW_ENCODINGS and not r["sample_rate"]:
        return _result("sample_rate_missing", 200, "Raw audio without sample_rate: the stream decodes to silence, 0 words.")
    if r["encoding"] in RAW_ENCODINGS and r["sample_rate"] != s["rate"]:
        return _result("sample_rate_mismatch", 200,
                       f"Declared {r['sample_rate']} Hz, audio is {s['rate']} Hz: words come back garbled, low confidence.")
    if (r["language"] or "en") != s["lang"]:
        return _result("language_mismatch", 200, f"Audio is {s['lang']}, request asks for {r['language'] or 'en'}: most words wrong.")
    if stream and s["max_gap_s"] >= 10 and (not r["keepalive_s"] or r["keepalive_s"] > KEEPALIVE_MAX_S):
        return _result("keepalive_missing", 1011, "Socket closed after 10 s of silence: no keepalive inside the limit.")
    if stream:
        first = 300 + (0 if r["interim_results"] else 1500) + max(0, r["endpointing_ms"] - 800)
        if first > 1000:
            return _result("latency_config", 200, f"First words after {first} ms: interim results off or endpointing too long.", first)
        return _result(None, 200, "Transcript returned, words match the sample.", first)
    return _result(None, 200, "Transcript returned, words match the sample.")


def patch_for(cause: str, request: dict, sample_id: str, plan: str) -> dict:
    s = SAMPLES[sample_id]
    return {
        "sample_rate_missing": {"sample_rate": s["rate"]},
        "sample_rate_mismatch": {"sample_rate": s["rate"]},
        "language_mismatch": {"language": s["lang"]},
        "keepalive_missing": {"keepalive_s": 5},
        "latency_config": {"interim_results": True, "endpointing_ms": 300},
        "model_retired": {"model": "general-v2"},
        "scope_missing": {"key_scopes": sorted({*request.get("key_scopes", []), "stt"})},
        "concurrency_limit": {"client_max_concurrency": PLANS[plan]},
    }[cause]


def diagnose_and_fix(request: dict, sample_id: str, plan: str = "growth") -> dict:
    original = run(request, sample_id, plan)
    current, patch, found = {**BASE, **request}, {}, []
    res = original
    for _ in range(len(CAUSES)):
        if res["ok"]:
            break
        found.append(res["cause"])
        step = patch_for(res["cause"], current, sample_id, plan)
        patch.update(step)
        current = {**current, **step}
        res = run(current, sample_id, plan)
    return {"original": original, "cause": original["cause"], "also_found": found[1:], "patch": patch,
            "fixed_request": current, "verified": res["ok"], "after": res}
