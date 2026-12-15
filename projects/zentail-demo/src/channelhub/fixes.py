from __future__ import annotations

import json
import re
import statistics
from typing import Any

from channelhub import adapters, db, jobs, llm

FIXABLE = ("title", "brand", "upc", "color", "material", "condition", "weight_g", "category")
RULES_LABEL = "Rules engine (no model)"
MODEL_LABEL = "Model proposal, checked by the channel's rules"


class FixRejected(Exception):
    def __init__(self, issues: list[dict[str, str]]):
        super().__init__("fix rejected by channel rules")
        self.issues = issues


class NotFixable(Exception):
    pass


def _shorten(title: str, limit: int) -> str:
    if len(title) <= limit:
        return title
    cut = title[: limit + 1]
    head = cut.rsplit(" ", 1)[0] if " " in cut else cut[:limit]
    return head.rstrip(" ,;-")[:limit]


def _check_digit(upc: str) -> str:
    body = upc[:11]
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(body))
    return body + str((10 - total % 10) % 10)


def rules_proposal(
    issues: list[dict[str, str]], product: dict[str, Any], peers: list[dict[str, Any]],
    title_max: int, colors: list[str],
) -> dict[str, Any]:
    fix: dict[str, Any] = {}
    for issue in issues:
        field, code = issue["field"], issue["code"]
        if field == "weight_g" and code == "missing_required":
            known = [p["weight_g"] for p in peers if p["weight_g"] > 0]
            if known:
                fix["weight_g"] = int(statistics.median(known))
        elif field == "title" and code == "too_long":
            fix["title"] = _shorten(product["title"], title_max)
        elif field == "color" and code in ("missing_required", "not_allowed"):
            words = re.findall(r"[a-z]+", product["title"].lower())
            hit = next((w for w in words if w in colors), None)
            if hit:
                fix["color"] = hit
        elif field == "upc" and code == "bad_check_digit":
            fix["upc"] = _check_digit(product["upc"])
    return fix


def _load(conn, sid: str, job_id: int) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    job = conn.execute("SELECT * FROM jobs WHERE sid=%s AND id=%s", (sid, job_id)).fetchone()
    if job is None:
        raise KeyError("job")
    product = conn.execute(
        "SELECT * FROM products WHERE sid=%s AND sku=%s", (sid, job["sku"])
    ).fetchone()
    listing = conn.execute(
        "SELECT * FROM listings WHERE sid=%s AND sku=%s AND channel=%s",
        (sid, job["sku"], job["channel"]),
    ).fetchone()
    if product is None or listing is None or listing["status"] != "error":
        raise NotFixable("this listing has no open error")
    return job, product, listing


def _clean(fix: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in fix.items():
        if k not in FIXABLE:
            continue
        if k == "weight_g":
            if isinstance(v, bool) or not isinstance(v, int | float):
                continue
            out[k] = int(v)
        else:
            out[k] = str(v)
    return out


def _model_proposal(issues: list[dict[str, str]], product: dict[str, Any], rules: list[str],
                    visitor: str) -> dict[str, Any] | None:
    system = (
        "You repair marketplace listing errors. Reply with one JSON object that maps product "
        "field names to corrected values. No prose."
    )
    prompt = json.dumps({"product": adapters.product_json(product), "errors": issues, "channel_rules": rules})
    text = llm.chat(system, prompt, visitor)
    if not text:
        return None
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return None
    return _clean(data) if isinstance(data, dict) else None


def validate_fix(channel: str, product: dict[str, Any], fix: dict[str, Any]) -> list[dict[str, str]]:
    return adapters.validate(channel, {**product, **fix})


def suggest(sid: str, job_id: int, use_model: bool = False) -> dict[str, Any]:
    with db.pool().connection() as conn:
        job, product, listing = _load(conn, sid, job_id)
        peers = conn.execute(
            "SELECT weight_g FROM products WHERE sid=%s AND category=%s AND sku <> %s",
            (sid, product["category"], product["sku"]),
        ).fetchall()
    meta = next(c for c in adapters.info()["channels"] if c["id"] == job["channel"])
    issues = listing["error"] or []
    source, tier, fix = "rules", RULES_LABEL, None
    if use_model:
        fix = _model_proposal(issues, product, meta["rules"], sid)
        if fix is not None:
            source, tier = "model", MODEL_LABEL
    if fix is None:
        fix = rules_proposal(issues, product, peers, meta["title_max"], adapters.info()["colors"])
    remaining = validate_fix(job["channel"], product, fix) if fix else issues
    return {
        "job_id": job_id,
        "channel": job["channel"],
        "sku": product["sku"],
        "errors": issues,
        "proposal": fix,
        "source": source,
        "tier": tier,
        "valid": bool(fix) and not remaining,
        "remaining_issues": remaining,
    }


def apply_fix(sid: str, job_id: int, fix: dict[str, Any]) -> dict[str, Any]:
    fix = _clean(fix)
    with db.pool().connection() as conn:
        job, product, _ = _load(conn, sid, job_id)
    if not fix:
        raise FixRejected([{"field": "-", "code": "empty", "message": "no usable fields in the fix"}])
    issues = validate_fix(job["channel"], product, fix)
    if issues:
        raise FixRejected(issues)
    sets = ", ".join(f"{k} = %({k})s" for k in fix)
    with db.pool().connection() as conn:
        conn.execute(
            f"UPDATE products SET {sets}, version = version + 1 WHERE sid = %(sid)s AND sku = %(sku)s",  # noqa: S608
            {**fix, "sid": sid, "sku": product["sku"]},
        )
        queued = jobs.enqueue(conn, sid, product["sku"])
        db.audit(conn, sid, "fix", f"{job['channel']} {product['sku']} applied {json.dumps(fix)}")
    return {"applied": fix, "queued": queued, "sku": product["sku"]}


def retry(sid: str, job_id: int) -> dict[str, Any]:
    with db.pool().connection() as conn:
        job, product, _ = _load(conn, sid, job_id)
        queued = jobs.enqueue(conn, sid, product["sku"], [job["channel"]])
    return {"queued": queued, "sku": product["sku"], "channel": job["channel"]}
