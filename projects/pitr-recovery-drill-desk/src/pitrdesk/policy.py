"""Recovery-objective check. The model may propose new settings; code range-checks them and
re-evaluates, so a proposal is kept only if it actually meets both objectives."""

from __future__ import annotations

import json
import re

from pitrdesk.planner import VERIFY_MIN, replay_minutes, restore_minutes

ARCHIVE_TIMEOUT = (30, 60, 120, 300, 900, 3600)
BACKUP_INTERVAL_H = (6, 12, 24, 48, 168)
RESTORE_JOBS = (1, 2, 4, 8)
DEFAULT = {"archive_timeout_s": 300, "backup_interval_h": 24, "restore_jobs": 4}


def evaluate(db_gb: float, s: dict, rpo_s: int, rto_min: int) -> dict:
    rpo = s["archive_timeout_s"]
    rto = (restore_minutes(db_gb, s["restore_jobs"]) + replay_minutes(s["backup_interval_h"] * 3600)
           + VERIFY_MIN)
    return {"worst_rpo_s": rpo, "worst_rto_min": round(rto, 1), "rpo_ok": rpo <= rpo_s,
            "rto_ok": rto <= rto_min}


def cost(s: dict) -> float:
    return 3600 / s["archive_timeout_s"] + 240 / s["backup_interval_h"] + 4 * s["restore_jobs"]


def rules_proposal(db_gb: float, rpo_s: int, rto_min: int) -> dict | None:
    best = None
    for a in ARCHIVE_TIMEOUT:
        for b in BACKUP_INTERVAL_H:
            for j in RESTORE_JOBS:
                s = {"archive_timeout_s": a, "backup_interval_h": b, "restore_jobs": j}
                e = evaluate(db_gb, s, rpo_s, rto_min)
                if e["rpo_ok"] and e["rto_ok"] and (best is None or cost(s) < cost(best)):
                    best = s
    return best


def validate(raw: object) -> tuple[dict | None, str]:
    if not isinstance(raw, dict):
        return None, "not a JSON object"
    out = {}
    for key, allowed in (("archive_timeout_s", ARCHIVE_TIMEOUT),
                         ("backup_interval_h", BACKUP_INTERVAL_H),
                         ("restore_jobs", RESTORE_JOBS)):
        v = raw.get(key)
        if not isinstance(v, int) or isinstance(v, bool) or v not in allowed:
            return None, f"{key}={v!r} is not one of {list(allowed)}"
        out[key] = v
    return out, ""


def parse_json(text: str) -> object:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in the answer")
    return json.loads(m.group(0))
