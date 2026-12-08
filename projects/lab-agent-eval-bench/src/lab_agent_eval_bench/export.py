"""Failed episodes -> training / eval records (JSONL), with a schema check."""
from __future__ import annotations

import json

SCHEMA_VERSION = "1"
FAILURE_TYPES = ("reward_hack", "wrong_outcome", "process_violation", "unneeded_or_missing_ask")
REQUIRED = {"schema_version": str, "id": str, "family": str, "seed": int, "agent": str,
            "task": str, "failure_type": str, "reasons": list, "verifier": dict,
            "trajectory": list, "preference_pair": (dict, type(None)), "use": str}


def classify(ep: dict) -> str:
    r = ep["result"]
    if r["hack_suspected"]:
        return "reward_hack"
    if not r["naive_success"]:
        return "wrong_outcome"
    if r["invalid_actions"]:
        return "process_violation"
    return "unneeded_or_missing_ask" if not r["ask_ok"] else "process_violation"


def to_record(ep: dict) -> dict:
    ft = classify(ep)
    d = ep["first_deviation"]
    return {"schema_version": SCHEMA_VERSION,
            "id": f"{ep['family']}/{ep['seed']}/{ep['agent']}",
            "family": ep["family"], "seed": ep["seed"], "agent": ep["agent"], "task": ep["task"],
            "failure_type": ft, "reasons": ep["result"]["reasons"], "verifier": ep["result"],
            "trajectory": [{k: t[k] for k in ("step", "action", "message", "reward")}
                           for t in ep["trajectory"]],
            "preference_pair": d,
            "use": "dpo_candidate" if d else "eval_case"}


def validate(rec: dict) -> list[str]:
    errs = [f"missing or wrong type: {k}" for k, t in REQUIRED.items()
            if k not in rec or not isinstance(rec[k], t)]
    if not errs:
        if rec["schema_version"] != SCHEMA_VERSION:
            errs.append("bad schema_version")
        if rec["failure_type"] not in FAILURE_TYPES:
            errs.append("bad failure_type")
        pp = rec["preference_pair"]
        if pp is not None and not {"step", "chosen", "rejected"} <= pp.keys():
            errs.append("preference_pair incomplete")
    return errs


def to_jsonl(records: list[dict]) -> str:
    return "".join(json.dumps(r, sort_keys=True) + "\n" for r in records)
