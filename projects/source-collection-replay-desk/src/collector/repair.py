"""Proposes a new extractor for a held batch. A model and a rules writer propose; the checks decide."""

from __future__ import annotations

import json
import re
from datetime import datetime

from . import sources as S
from .llm import gateway_chat
from .pipeline import Collector, extract

SYSTEM = ("You map columns of a changed data source to a fixed schema. Reply with exactly five lines, "
          "field=column, using only the column names given. Fields: key, title, place, observed (a date), "
          "value (a number). No other text.")


def columns(sid: str, pages: list[str]) -> dict[str, list[str]]:
    rows = [r for body in pages for r in S.parse(sid, body)]
    return {c: [str(r.get(c, "")) for r in rows] for c in rows[0]} if rows else {}


def rules_map(cols: dict, known: dict[str, set]) -> dict | None:
    """Matches columns by overlap with values already held, then by the shape of what is left."""
    mapping: dict[str, str] = {}
    free = dict(cols)
    for f in ("key", "title", "place", "observed", "value"):
        best = max(free, key=lambda c: len(set(free[c]) & known[f]), default=None)
        if best and len(set(free[best]) & known[f]) >= 3:
            mapping[f] = best
            del free[best]
    shapes = {"observed": r"\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2}", "value": r"\d+"}
    for f, pat in shapes.items():
        if f not in mapping:
            hit = [c for c, v in free.items() if v and all(re.fullmatch(pat, x) for x in v)]
            if len(hit) == 1:
                mapping[f] = hit[0]
                del free[hit[0]]
    return mapping if len(mapping) == len(S.FIELDS) else None


def model_map(cols: dict, visitor: str) -> tuple[dict | None, str]:
    prompt = "Columns and a sample value each:\n" + "\n".join(f"{c}: {v[0]}" for c, v in cols.items())
    got = gateway_chat(SYSTEM, prompt, visitor=visitor, max_tokens=70, timeout=15.0)
    if got is None:
        return None, "No model configured; the rules writer proposed."
    if "error" in got:
        return None, f"Model unavailable ({got['error']}); the rules writer proposed."
    pairs = dict(re.findall(r"^\W*(key|title|place|observed|value)\s*[=:]\s*(.+?)\s*$", got["text"], re.M))
    label = f"{got['label']} (tier {got['tier']}, {got['ms']} ms)"
    if set(pairs) != set(S.FIELDS) or not set(pairs.values()) <= set(cols) or len(set(pairs.values())) != 5:
        return None, f"Model {label} did not return a complete mapping onto real columns; discarded."
    return pairs, f"Model {label} proposed a mapping."


def propose(c: Collector, sid: str, visitor: str = "", use_model: bool = True) -> dict:
    last, held = c.last[sid], c.held(sid)
    if last["ok"]:
        raise ValueError("this source is passing")
    failed = {x["name"] for x in last["checks"] if not x["ok"]}
    if last["blocked"]:
        return {"action": "escalate", "diagnosis": "The source now asks for a login and a CAPTCHA.",
                "advice": "A person decides whether we are allowed to collect it. Nothing is bypassed.",
                "attempts": [], "proposal": None}
    if "complete" in failed:
        return {"action": "wait", "diagnosis": "Part of the source did not come back, so the batch is incomplete.",
                "advice": "The code is fine. Keep the batch held and backfill when the source recovers.",
                "attempts": [], "proposal": None}
    snap = held[-1]
    pages = json.loads(snap["pages"])
    cols = columns(sid, pages)
    current = c.active(sid)
    stored = c.db.execute("select * from records where source=?", (sid,)).fetchall()
    known = {f: {str(r[f]) for r in stored} for f in S.FIELDS}
    candidates, note = [], "Column names did not change, so no model was needed."
    if not set(current["map"].values()) <= set(cols):
        if use_model:
            m, note = model_map(cols, visitor)
            if m:
                candidates.append(("model", m))
        else:
            note = "Rules writer only."
        m = rules_map(cols, known)
        if m:
            candidates.append(("rules", m))
    else:
        candidates.append(("rules", dict(current["map"])))
    attempts, winner = [], None
    for who, mapping in candidates:
        for dates in ("iso", "dmy"):
            for scale in (1, 1000):
                spec = {"map": mapping, "dates": dates, "scale": scale}
                checks = c.check(sid, pages, spec, snap["expected"], datetime.fromisoformat(snap["fetched_at"]))
                bad = [f"{x['title']}: {x['evidence']}" for x in checks if not x["ok"]]
                attempts.append({"source": who, "spec": spec, "ok": not bad, "failed": bad})
                if not bad:
                    winner = (who, spec, checks)
                    break
            if winner:
                break
        if winner:
            break
    what = "The column names changed." if not set(current["map"].values()) <= set(cols) else (
        "The page loads and the columns are the same, but the values no longer match what we hold.")
    if not winner:
        return {"action": "escalate", "diagnosis": what, "advice": "No candidate passed the checks. A person takes it.",
                "model_note": note, "attempts": attempts[-4:], "proposal": None}
    who, spec, checks = winner
    diff = []
    for f in S.FIELDS:
        if spec["map"][f] != current["map"][f]:
            diff += [f"- {f}: {current['map'][f]}", f"+ {f}: {spec['map'][f]}"]
    for k in ("dates", "scale"):
        if spec[k] != current[k]:
            diff += [f"- {k}: {current[k]}", f"+ {k}: {spec[k]}"]
    rows = extract(sid, pages, spec)[0]
    return {"action": "approve", "diagnosis": what, "model_note": note,
            "attempts": attempts[:-1][-3:] + attempts[-1:],
            "proposal": {"by": who, "spec": spec, "diff": diff, "rows": rows[:4], "row_count": len(rows),
                         "checks": checks, "held_snapshots": len(held)}}
