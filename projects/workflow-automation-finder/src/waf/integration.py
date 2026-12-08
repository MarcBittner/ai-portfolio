"""Synthesise a webhook integration from recorded deliveries, validate it against them,
and diagnose failures. Everything here is deterministic; a model never decides whether an
artefact is ready."""

import hmac
import json
from collections import Counter
from difflib import SequenceMatcher
from typing import Any

from waf.data import CUSTOMERS, canonical, sign, samples

CASTS = {
    "identity": lambda v: v,
    "upper": lambda v: str(v).upper(),
    "lower": lambda v: str(v).lower(),
    "int": lambda v: int(v),
    "str": lambda v: str(v),
    "date_only": lambda v: str(v)[:10],
    "dollars_to_cents": lambda v: round(float(v) * 100),
}
_CAST_ORDER = list(CASTS)
PREFIXES = ("", "sha256=")


def leaf_paths(obj: Any, prefix: str = "") -> dict[str, Any]:
    out = {}
    for k, v in obj.items():
        p = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(leaf_paths(v, p))
        else:
            out[p] = v
    return out


def _apply_cast(cast: str, value: Any) -> Any:
    try:
        return CASTS[cast](value)
    except (ValueError, TypeError, KeyError):
        return _Bad


class _BadValue:
    def __repr__(self) -> str:
        return "<uncastable>"


_Bad = _BadValue()


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a.split(".")[-1], b).ratio()


def synthesise(cid: str, step: str | None = None) -> dict:
    c = CUSTOMERS[cid]
    env = c["environment"]
    train = [s for s in samples(cid) if s["era"] == "spec"]
    mapping, unmapped = {}, []
    for target in c["target_schema"]:
        found = None
        paths = sorted(leaf_paths(train[0]["body"]), key=lambda p: -_similar(p, target))
        for cast in _CAST_ORDER:
            for path in paths:
                if all(_apply_cast(cast, leaf_paths(s["body"]).get(path)) ==
                       s["expected"][target] for s in train):
                    found = {"from": path, "cast": cast}
                    break
            if found:
                break
        if found:
            mapping[target] = found
        else:
            unmapped.append(target)
    signature = _learn_signature(train, c["secret"]) or {
        "header": env["sig_header"], "prefix": env["sig_prefix"]}
    return {"customer": cid, "step": step or c["live_step"], "event": env["event"],
            "signature": {**signature, "algo": "hmac-sha256"},
            "mapping": mapping, "unmapped": unmapped, "idempotency_key": "id",
            "trained_on": [s["id"] for s in train]}


def _learn_signature(train: list[dict], secret: str) -> dict | None:
    for header in train[0]["headers"]:
        for prefix in PREFIXES:
            if all(s["headers"].get(header) == prefix + sign(secret, s["body"])
                   for s in train):
                return {"header": header, "prefix": prefix}
    return None


def _accepted(sig: dict) -> list[dict]:
    return [{"header": sig["header"], "prefix": sig["prefix"]}, *sig.get("also", [])]


def _check_signature(config: dict, secret: str, sample: dict) -> dict | None:
    sig = config["signature"]
    present = next((a for a in _accepted(sig) if a["header"] in sample["headers"]), None)
    if present is None:
        for header, value in sample["headers"].items():
            for prefix in PREFIXES:
                if hmac.compare_digest(value, prefix + sign(secret, sample["body"])):
                    return {"cause": "signature_header_changed",
                            "detail": f"signature now arrives in '{header}'"
                                      + (f" with prefix '{prefix}'" if prefix else ""),
                            "fix": {"header": header, "prefix": prefix}}
        return {"cause": "signature_missing", "detail": "no header carries a signature"}
    expected = present["prefix"] + sign(secret, sample["body"])
    if not hmac.compare_digest(sample["headers"][present["header"]], expected):
        return {"cause": "signature_invalid",
                "detail": "signature does not match the body; reject, do not map"}
    return None


def run_mapping(config: dict, body: dict) -> tuple[dict, list[dict]]:
    flat = leaf_paths(body)
    out, errors = {}, []
    for target, rule in config["mapping"].items():
        path = next((p for p in (rule["from"], *rule.get("fallback", [])) if p in flat), None)
        if path is None:
            errors.append({"field": target, "kind": "missing", "path": rule["from"]})
            continue
        value = _apply_cast(rule["cast"], flat[path])
        if value is _Bad:
            errors.append({"field": target, "kind": "uncastable", "path": path})
        else:
            out[target] = value
    return out, errors


def _classify_field(config: dict, sample: dict, err_or_diff: dict) -> dict:
    target = err_or_diff["field"]
    want = sample["expected"][target]
    flat = leaf_paths(sample["body"])
    rule = config["mapping"].get(target)
    if err_or_diff["kind"] == "missing":
        for path, value in flat.items():
            for cast in _CAST_ORDER:
                if _apply_cast(cast, value) == want:
                    return {"cause": "field_renamed", "field": target,
                            "detail": f"'{rule['from']}' is gone; '{path}' now carries {target}",
                            "fix": {"from": rule["from"], "cast": rule["cast"],
                                    "fallback": [*rule.get("fallback", []), path]}}
        return {"cause": "field_missing", "field": target,
                "detail": f"'{rule['from']}' is absent and no other field matches {target}"}
    path = next((p for p in (rule["from"], *rule.get("fallback", [])) if p in flat),
                rule["from"]) if rule else None
    for cast in _CAST_ORDER:
        if rule and _apply_cast(cast, flat.get(path)) == want:
            return {"cause": "type_changed", "field": target,
                    "detail": f"{path} now needs cast '{cast}' (was '{rule['cast']}')",
                    "fix": {**rule, "cast": cast}}
    return {"cause": "value_mismatch", "field": target,
            "detail": f"{target} differs from the recorded expectation"}


def validate(cid: str, config: dict, recorded: list[dict] | None = None) -> dict:
    c = CUSTOMERS[cid]
    results = []
    for s in recorded or samples(cid):
        failure = _check_signature(config, c["secret"], s)
        field_failures = []
        if failure is None:
            out, errors = run_mapping(config, s["body"])
            for e in errors:
                field_failures.append(_classify_field(config, s, e))
            for target, want in s["expected"].items():
                if target in out and out[target] != want:
                    field_failures.append(
                        _classify_field(config, s, {"field": target, "kind": "diff"}))
            for target in s["expected"]:
                if target not in config["mapping"]:
                    field_failures.append({"cause": "field_unmapped", "field": target,
                                           "detail": f"no mapping for {target}"})
        problems = [failure] if failure else field_failures
        results.append({"sample": s["id"], "era": s["era"], "ok": not problems,
                        "problems": problems})
    failed = [r for r in results if not r["ok"]]
    return {"customer": cid, "passed": not failed and not config.get("unmapped"),
            "samples": len(results), "failed": len(failed),
            "failing_eras": sorted({r["era"] for r in failed}), "results": results}


def diagnose(cid: str, config: dict, recorded: list[dict] | None = None) -> dict:
    report = validate(cid, config, recorded)
    if report["passed"]:
        return {"customer": cid, "cause": "none", "detail": "all recorded deliveries pass",
                "fixed": False, "config": config, "validation": _brief(report)}
    causes = Counter(p["cause"] for r in report["results"] for p in r["problems"])
    cause = causes.most_common(1)[0][0]
    fix_problem = next(p for r in report["results"] for p in r["problems"]
                       if p["cause"] == cause)
    patched = json.loads(json.dumps(config))
    if cause == "signature_header_changed":
        patched["signature"]["also"] = [*patched["signature"].get("also", []),
                                        fix_problem["fix"]]
    elif "fix" in fix_problem:
        patched["mapping"][fix_problem["field"]] = fix_problem["fix"]
    after = validate(cid, patched, recorded)
    return {"customer": cid, "cause": cause, "detail": fix_problem["detail"],
            "affected": report["failed"], "of": report["samples"],
            "failing_eras": report["failing_eras"],
            "fixed": after["passed"], "config": patched if after["passed"] else config,
            "validation": _brief(after),
            "next": ("Patch applied and re-validated on every recorded delivery."
                     if after["passed"] else
                     "No safe automatic fix: ask the sender, keep the manual path.")}


def _brief(report: dict) -> dict:
    return {k: report[k] for k in ("passed", "samples", "failed")}


def render_handler(config: dict) -> str:
    """The deliverable: a standalone FastAPI webhook handler. The secret comes from the
    environment; the mapping is data, so a fix is a config change."""
    cfg = json.dumps({k: config[k] for k in ("event", "signature", "mapping",
                                             "idempotency_key")}, indent=2)
    return f'''import hashlib, hmac, json, os
from fastapi import FastAPI, Header, HTTPException, Request

CONFIG = json.loads({cfg!r})
CASTS = {{"identity": lambda v: v, "upper": lambda v: str(v).upper(),
         "lower": lambda v: str(v).lower(), "int": int, "str": str,
         "date_only": lambda v: str(v)[:10],
         "dollars_to_cents": lambda v: round(float(v) * 100)}}
SEEN: set[str] = set()
app = FastAPI()


def dig(body, rule):
    for path in [rule["from"], *rule.get("fallback", [])]:
        try:
            node = body
            for part in path.split("."):
                node = node[part]
            return node
        except KeyError:
            continue
    raise KeyError(rule["from"])


@app.post("/webhook")
async def webhook(request: Request):
    raw = await request.body()
    body = json.loads(raw)
    sig = next((a for a in [CONFIG["signature"], *CONFIG["signature"].get("also", [])]
                if a["header"] in request.headers), CONFIG["signature"])
    want = sig["prefix"] + hmac.new(os.environ["WEBHOOK_SECRET"].encode(),
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode(),
        hashlib.sha256).hexdigest()
    if not hmac.compare_digest(request.headers.get(sig["header"], ""), want):
        raise HTTPException(401, "bad signature")
    if body[CONFIG["idempotency_key"]] in SEEN:
        return {{"status": "duplicate"}}
    try:
        record = {{t: CASTS[r["cast"]](dig(body, r))
                  for t, r in CONFIG["mapping"].items()}}
    except (KeyError, ValueError) as exc:
        raise HTTPException(422, f"payload shape changed: {{exc!r}}")
    SEEN.add(body[CONFIG["idempotency_key"]])
    return {{"status": "forwarded", "record": record}}
'''


def build(cid: str, step: str | None = None) -> dict:
    config = synthesise(cid, step)
    return {"status": "draft", "config": config, "handler_py": render_handler(config),
            "mcp_tool": {"name": f"replay_{cid}_delivery",
                         "description": f"Re-run a failed '{config['event']}' delivery "
                                        "through the handler by event id.",
                         "inputSchema": {"type": "object", "required": ["event_id"],
                                         "properties": {"event_id": {"type": "string"}}}},
            "note": "draft until validate_integration passes on every recorded delivery"}


__all__ = ["build", "validate", "diagnose", "synthesise", "run_mapping", "canonical"]
