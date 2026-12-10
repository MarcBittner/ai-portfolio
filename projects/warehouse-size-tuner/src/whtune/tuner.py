"""The deterministic tuner (a grid replay), the model's prompt and reply parser, the rollout
plan, and the one orchestration that says honestly who proposed what."""

from __future__ import annotations

import json
import re
import sqlite3

from whtune import history, llm
from whtune.history import CREDITS
from whtune.replay import Rejected, check, simulate, verify

SUSPENDS = [60, 120, 300, 600]

SYSTEM = ("You tune cloud data warehouse settings to cut credits without slowing queries. "
          "Sizes: XSMALL, SMALL, MEDIUM, LARGE, XLARGE (each doubles credits per hour). "
          'Reply with JSON only: {"size": "SMALL", "auto_suspend": 120}')


def grid(qs: list[history.Query], wh: dict) -> list[dict]:
    current = simulate(qs, wh["size"], wh["auto_suspend"])
    out = []
    for size in CREDITS:
        for suspend in sorted({*SUSPENDS, wh["auto_suspend"]}):
            sim = simulate(qs, size, suspend)
            try:
                check(current, sim)
                reason = ""
            except Rejected as exc:
                reason = str(exc)
            out.append({"size": size, "auto_suspend": suspend, "credits": sim["credits"],
                        "p95_s": sim["p95_s"], "spills": sim["spills"], "ok": not reason,
                        "reason": reason})
    return out


def deterministic(qs: list[history.Query], wh: dict) -> dict | None:
    ok = [g for g in grid(qs, wh) if g["ok"]]
    if not ok:
        return None
    best = min(ok, key=lambda g: (g["credits"], g["p95_s"]))
    return {"size": best["size"], "auto_suspend": best["auto_suspend"]}


def prompt(con: sqlite3.Connection, wh: dict) -> str:
    p = history.profile(con, wh["name"])
    return (f"Warehouse {wh['name']}: {wh['purpose']}. Now {wh['size']}, auto_suspend "
            f"{wh['auto_suspend']}s. Last 24h: {p['queries']} queries between hour "
            f"{p['first_hour']} and {p['last_hour']}, {p['busy_s']}s busy in total, peak memory "
            f"{p['peak_mem_units']}x an XSMALL node, average serial fraction "
            f"{p['avg_serial_frac']}. Propose the cheapest setting that keeps p95 latency within "
            "10% and causes no spills.")


def parse(text: str) -> dict:
    m = re.search(r"\{.*?\}", text, re.S)
    if not m:
        raise ValueError("no JSON in the reply")
    d = json.loads(m.group(0))
    if not isinstance(d, dict):
        raise ValueError("the reply is not an object")
    return {"size": d.get("size"), "auto_suspend": d.get("auto_suspend")}


def ask_model(con: sqlite3.Connection, wh: dict, visitor: str = "") -> dict:
    r = llm.chat(SYSTEM, prompt(con, wh), visitor=visitor, max_tokens=60)
    return {"proposal": parse(r["text"]), "raw": r["text"],
            "tier": f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")}


def rollout(wh: dict, size: str, suspend: int, p95_limit: float) -> list[dict]:
    name = wh["name"]
    return [
        {"step": "Apply the new settings (takes effect for new queries; running ones finish "
                 "on the old size)",
         "sql": f"ALTER WAREHOUSE {name} SET WAREHOUSE_SIZE = '{size}' AUTO_SUSPEND = {suspend};"},
        {"step": f"Watch 24 hours of live queries: p95 must stay under {p95_limit}s and no "
                 "query may spill",
         "sql": "SELECT APPROX_PERCENTILE(execution_time, 0.95) / 1000, "
                "SUM(IFF(bytes_spilled_to_local_storage > 0, 1, 0)) FROM query_history "
                f"WHERE warehouse_name = '{name}' AND start_time > DATEADD(hour, -24, "
                "CURRENT_TIMESTAMP());"},
        {"step": "Revert automatically if either check fails",
         "sql": f"ALTER WAREHOUSE {name} SET WAREHOUSE_SIZE = '{wh['size']}' "
                f"AUTO_SUSPEND = {wh['auto_suspend']};"},
    ]


def tune(con: sqlite3.Connection, name: str, use_model: bool, visitor: str = "") -> dict:
    wh = history.warehouse(con, name)
    qs = history.queries(con, name)
    candidates = grid(qs, wh)
    det = deterministic(qs, wh)
    out: dict = {"warehouse": wh, "profile": history.profile(con, name),
                 "profile_sql": history.PROFILE_SQL, "candidates": candidates,
                 "current": simulate(qs, wh["size"], wh["auto_suspend"]),
                 "deterministic": None, "model": None, "chosen": None, "abstain": det is None}
    if det:
        out["deterministic"] = {"proposal": det, "result": verify(qs, wh, det)}
    if use_model:
        try:
            m = ask_model(con, wh, visitor)
            entry = {"proposal": m["proposal"], "raw": m["raw"], "tier": m["tier"]}
            try:
                entry["result"] = verify(qs, wh, m["proposal"])
                entry["label"] = f"Proposed by {m['tier']}; replayed and accepted."
                out["chosen"] = "model"
            except Rejected as exc:
                entry.update(result=None, reason=str(exc),
                             label=f"Model proposal from {m['tier']} rejected: {exc}.")
            out["model"] = entry
        except (llm.GatewayUnavailable, ValueError) as exc:
            out["model"] = {"proposal": None, "result": None, "reason": str(exc),
                            "label": f"No usable model answer ({exc})."}
    if out["chosen"] is None and det:
        out["chosen"] = "deterministic"
    if out["chosen"]:
        res = out[out["chosen"]]["result"]
        limit = round(res["current"]["p95_s"] * 1.1, 2)
        out["rollout"] = rollout(wh, res["proposed"]["size"], res["proposed"]["auto_suspend"],
                                 limit)
    return out
