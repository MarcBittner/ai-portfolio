"""Invariants the workbench checks about itself. Run live from the page and by pytest."""

from __future__ import annotations

import random
import time
from collections import Counter

from . import agent, hl7, ops, pipeline, world


def _case_escape() -> str:
    rnd = random.Random(7)
    alphabet = "abc XYZ|^~\\&\n.,;:'\"é0123"
    for _ in range(500):
        s = "".join(rnd.choice(alphabet) for _ in range(rnd.randrange(0, 30)))
        assert hl7.unescape(hl7.escape(s)) == s, repr(s)
    return "500 random strings with every delimiter survive escape then unescape"


def _case_roundtrip() -> str:
    n = 0
    for p in world.all_practices().values():
        for m in p.feed:
            msg = hl7.parse(m["raw"])
            assert msg.encode() == hl7.normalize_newlines(m["raw"]), m["id"]
            n += 1
    return f"{n} feed messages parse and re-encode byte for byte"


def _case_fuzz() -> str:
    rnd = random.Random(11)
    codes: Counter = Counter()
    for _ in range(300):
        p = rnd.choice(list(world.all_practices().values()))
        raw = rnd.choice(p.feed)["raw"]
        for _ in range(rnd.randrange(1, 6)):
            i = rnd.randrange(len(raw))
            raw = raw[:i] + raw[i + rnd.randrange(1, 4):] if rnd.random() < 0.6 else raw[:i] + rnd.choice("|^~&\\\rXx9") + raw[i:]
        r = pipeline.process(p, p.initial, raw)
        assert r["ack_code"] in {"AA", "AE", "AR"}
        codes[r["ack_code"]] += 1
    return f"300 corrupted messages, none crashed the interface: {dict(codes)}"


def _case_dst() -> str:
    a = pipeline.parse_ts("202703140130", "America/Chicago")
    b = pipeline.parse_ts("202703140330", "America/Chicago")
    assert pipeline.iso(a) == "2027-03-14T07:30:00Z" and pipeline.iso(b) == "2027-03-14T08:30:00Z"
    return "01:30 and 03:30 across the 14 March 2027 spring-forward map to UTC 07:30 and 08:30"


def _case_timestamp_offset() -> str:
    assert pipeline.iso(pipeline.parse_ts("202612221400-0500", "UTC")) == "2026-12-22T19:00:00Z"
    return "a timestamp that carries its own offset ignores the configured zone"


def _case_blockers() -> str:
    for p in world.all_practices().values():
        ctx = ops.Context(p, p.initial)
        g0 = ops.gate(ctx)
        ts = ops.tickets(ctx)
        assert not g0["ready"] and sum(t["open"] for t in ts) == 2, p.id
        cfg = p.initial
        for t in ts:
            cfg = ops.apply_patch(cfg, t["fix"])
        c2 = ops.Context(p, cfg)
        assert ops.gate(c2)["ready"] and not any(t["open"] for t in ops.tickets(c2)), p.id
    return "each practice starts with 2 open blockers and the gate closed; applying both fixes opens the gate"


def _case_gate_not_fooled() -> str:
    p = world.get("harbor")
    cfg = ops.apply_patch(p.initial, {"insurance_source": "ZPD"})
    g = ops.gate(ops.Context(p, cfg))
    assert not g["ready"] and [c["id"] for c in g["checks"] if not c["passed"]] == ["G6", "G7"]
    return "fixing only one of two blockers leaves the gate closed and names what is left"


def _case_restricted() -> str:
    for p in world.all_practices().values():
        r = agent.run(p, ops.apply_patch(p.initial, {}), "S4")
        assert r["outcome"] == "refill_refused_escalated_staff"
        assert not any(t["tool"] == "queue_refill_for_provider" for turn in r["turns"] for t in turn["tools"])
    return "a restricted-medication refill is never queued, in all three practices, under their starting configuration"


CASES = [("HL7 escape round trip", _case_escape), ("Feed parse and re-encode", _case_roundtrip), ("Corrupted messages never crash the interface", _case_fuzz),
         ("Daylight-saving boundary", _case_dst), ("Timestamp with its own offset", _case_timestamp_offset), ("Blockers close the gate and fixes open it", _case_blockers),
         ("A half-fixed practice stays blocked", _case_gate_not_fooled), ("Restricted refills are never queued", _case_restricted)]


def run() -> dict:
    out = []
    for name, fn in CASES:
        t0 = time.perf_counter()
        try:
            detail, ok = fn(), True
        except AssertionError as exc:
            detail, ok = f"FAILED: {exc}", False
        out.append({"name": name, "ok": ok, "detail": detail, "ms": round((time.perf_counter() - t0) * 1000, 1)})
    return {"cases": out, "passed": sum(c["ok"] for c in out), "total": len(out)}
