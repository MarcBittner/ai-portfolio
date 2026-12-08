"""Route one statement: plan it, run it, prove it. For queries the planner cannot split, ask the
model for a scatter/merge pair, verify it by running it, and fall back to the known rewrite."""

from __future__ import annotations

import json
import re

from shardrouter import llm
from shardrouter.cases import CASES
from shardrouter.data import SCHEMA_TEXT, SHARD_KEY, Cluster, cluster
from shardrouter.execute import check_proposal, execute, prove
from shardrouter.guard import Rejected
from shardrouter.planner import plan

SYSTEM = (
    "You rewrite one Postgres query so it can run on a hash-sharded cluster. Rows are placed on "
    f"shards by {SHARD_KEY}, so all rows of one customer are on one shard. Reply with JSON only: "
    '{"scatter": "<SELECT run on every shard over orders/customers/regions>", '
    '"merge": "<SELECT over the gathered rows, which are a table named partials>"}. '
    "Do real work per shard (aggregate there), keep the scatter output small, no comments."
)


def _squash(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip().lower().rstrip(";")


def known_rewrite(sql: str) -> dict | None:
    for c in CASES:
        if c.rewrite and _squash(c.sql) == _squash(sql):
            return c.rewrite
    return None


def _tier(r: dict) -> str:
    return f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")


def ask_model(sql: str, visitor: str) -> dict:
    r = llm.chat(SYSTEM, f"Schema:\n{SCHEMA_TEXT}\n\nQuery:\n{sql}", visitor, max_tokens=220)
    text = r["text"]
    a, b = text.find("{"), text.rfind("}")
    try:
        obj = json.loads(text[a:b + 1])
        proposal = {"scatter": obj["scatter"], "merge": obj["merge"]}
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError("the model did not return the scatter/merge JSON") from exc
    return {"proposal": proposal, "raw": text, "tier": _tier(r)}


def _result(c: Cluster, sql: str, got: dict, proof: dict) -> dict:
    return {"cols": got["cols"], "rows": [list(r) for r in got["rows"][:50]],
            "row_count": len(got["rows"]), "pulled": got["pulled"], **proof}


def _rewrite(c: Cluster, sql: str, use_model: bool, visitor: str, out: dict) -> dict:
    known = known_rewrite(sql)
    if use_model:
        try:
            m = ask_model(sql, visitor)
            entry = {"proposal": m["proposal"], "raw": m["raw"], "tier": m["tier"]}
            try:
                res = check_proposal(c, sql, **m["proposal"])
                entry["accepted"] = True
                entry["label"] = (f"Proposed by {m['tier']}; accepted because it equals the "
                                  "single-database answer.")
                out["chosen"] = "model"
                out["proposal"] = m["proposal"]
                out["result"] = _result(c, sql, res, res)
            except Rejected as exc:
                entry.update(accepted=False, reason=str(exc),
                             label=f"Proposal from {m['tier']} rejected: {exc}.")
            out["model"] = entry
        except (llm.GatewayUnavailable, ValueError) as exc:
            out["model"] = {"accepted": False, "reason": str(exc),
                            "label": f"No usable model answer ({exc})."}
    if out["chosen"] is None and known:
        try:
            res = check_proposal(c, sql, **known)
            out["chosen"] = "known"
            out["proposal"] = known
            out["result"] = _result(c, sql, res, res)
        except Rejected as exc:  # pragma: no cover - guarded by tests
            out["note"] = f"Known rewrite failed: {exc}"
    if out["chosen"] is None:
        out["note"] = "No verified rewrite. The router will not guess."
    return out


def route(sql: str, n: int = 4, use_model: bool = False, visitor: str = "") -> dict:
    c = cluster(n)
    p = plan(sql, n)
    out: dict = {"plan": p.dump(), "n": n, "chosen": None, "model": None, "result": None,
                 "proposal": None, "note": ""}
    if p.kind in ("blocked",) or (p.kind == "direct" and not p.executes):
        return out
    if p.kind == "rewrite":
        return _rewrite(c, sql, use_model, visitor, out)
    try:
        got = execute(c, p)
    except Exception as exc:
        out["plan"]["kind"] = "blocked"
        out["plan"]["reasons"].append(f"the shards rejected the SQL: {exc}")
        return out
    out["chosen"] = "planner"
    out["result"] = _result(c, sql, got, prove(c, sql, got))
    return out
