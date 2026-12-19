"""Offline eval on held-out labels. Runs with the service credential, outside any firm's scope, like a CI job."""
from __future__ import annotations

import time

from . import rag, redact, rules, trace
from .pg import Db


def run(db: Db, per_firm: int = 120) -> dict:
    rows = db.admin_rows(
        "select * from (select l.id, l.name, l.message, l.firm_id, f.slug, g.case_type as gold, g.chunk_slug, "
        "row_number() over (partition by l.firm_id order by md5(l.id::text)) rn "
        "from leads l join eval_gold g on g.lead_id = l.id join firms f on f.id = l.firm_id) x where rn <= %s order by slug, rn", per_firm)
    per: dict[str, dict] = {}
    misses = []
    lat = []
    for r in rows:
        red, _ = redact.redact(r["message"], r["name"])
        cls = rules.classify(red)
        ok_cls = cls["case_type"] == r["gold"]
        with db.admin_conn() as s:
            t0 = time.perf_counter()
            chunks = rag.retrieve(s, str(r["firm_id"]), red, cls["case_type"])
            lat.append((time.perf_counter() - t0) * 1000)
        ok_ret = r["chunk_slug"] in [c["slug"] for c in chunks]
        p = per.setdefault(r["slug"], {"n": 0, "cls": 0, "ret": 0})
        p["n"] += 1
        p["cls"] += ok_cls
        p["ret"] += ok_ret
        if not (ok_cls and ok_ret) and len(misses) < 14:
            misses.append({"firm": r["slug"], "gold": r["gold"], "predicted": cls["case_type"], "retrieval_hit": ok_ret,
                           "text": red[:220]})
    n = sum(p["n"] for p in per.values())
    return {"n": n, "classification": round(sum(p["cls"] for p in per.values()) / n, 3) if n else 0,
            "retrieval_hit3": round(sum(p["ret"] for p in per.values()) / n, 3) if n else 0,
            "retrieval_p50_ms": round(trace.percentile(lat, 50), 2), "retrieval_p95_ms": round(trace.percentile(lat, 95), 2),
            "per_firm": {k: {"n": v["n"], "classification": round(v["cls"] / v["n"], 3), "retrieval_hit3": round(v["ret"] / v["n"], 3)}
                         for k, v in per.items()}, "misses": misses}
