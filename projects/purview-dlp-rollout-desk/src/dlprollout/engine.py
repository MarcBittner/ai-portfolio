"""Replay a tuned policy over the audit events, decide whether it may move up a stage, and report."""

from .data import CHANNELS, CONFIDENCE_LEVELS, DAYS, EVENTS, POLICIES

STAGES = ["audit", "tip", "override", "block"]
STAGE_NAMES = {"audit": "Audit only", "tip": "Policy tip", "override": "Block with override", "block": "Block"}
WEEKS = DAYS / 7
# next stage -> (lowest precision, most legitimate interruptions a week, most leaks let through)
GATES = {"tip": (0.50, 40, None), "override": (0.80, 6, 6), "block": (0.95, 1, 4)}
BY_ID = {p["id"]: p for p in POLICIES}


def clean(policy_id: str, config: dict) -> dict:
    policy = BY_ID[policy_id]
    known = {e["id"] for e in policy["exceptions"]}
    bad = [e for e in config.get("exceptions", []) if e not in known]
    if bad:
        raise ValueError(f"unknown exception: {bad[0]}")
    if config.get("min_confidence", 65) not in CONFIDENCE_LEVELS:
        raise ValueError("min_confidence must be 65, 75 or 85")
    if config.get("stage", "audit") not in STAGES:
        raise ValueError("unknown stage")
    return {
        "stage": config.get("stage", "audit"),
        "min_count": int(config.get("min_count", 1)),
        "min_confidence": int(config.get("min_confidence", 65)),
        "exceptions": sorted(set(config.get("exceptions", []))),
    }


def matches(event: dict, config: dict) -> bool:
    return (event["count"] >= config["min_count"] and event["confidence"] >= config["min_confidence"]
            and event["exception"] not in config["exceptions"])


def simulate(policy_id: str, config: dict) -> dict:
    cfg = clean(policy_id, config)
    events = [e for e in EVENTS if e["policy"] == policy_id]
    hit = [e for e in events if matches(e, cfg)]
    caught = sum(e["leak"] for e in hit)
    false = len(hit) - caught
    leaks = sum(e["leak"] for e in events)
    by_dept: dict[str, dict] = {}
    for e in hit:
        row = by_dept.setdefault(e["dept"], {"dept": e["dept"], "leaks": 0, "legitimate": 0, "people": set()})
        row["leaks" if e["leak"] else "legitimate"] += 1
        row["people"].add(e["user"])
    stories: dict[str, dict] = {}
    for e in events:
        row = stories.setdefault(
            e["story"], {"story": e["story"], "dept": e["dept"], "leak": e["leak"], "events": 0, "matched": 0})
        row["events"] += 1
        row["matched"] += matches(e, cfg)
    return {
        "config": cfg, "events": len(events), "matched": len(hit), "leaks": leaks, "caught": caught,
        "missed": leaks - caught, "false_positives": false,
        "precision": round(caught / len(hit), 3) if hit else None,
        "legitimate_per_week": round(false / WEEKS, 1),
        "departments": sorted(
            ({**r, "people": len(r["people"])} for r in by_dept.values()), key=lambda r: -r["legitimate"]),
        "stories": list(stories.values()),
    }


def gate(policy_id: str, config: dict, approver: str = "", rollback: str = "") -> dict:
    result = simulate(policy_id, config)
    stage = result["config"]["stage"]
    if stage == "block":
        return {"next": None, "ready": False, "checks": [], "result": result}
    nxt = STAGES[STAGES.index(stage) + 1]
    floor, ceiling, leak_cap = GATES[nxt]
    precision = result["precision"] or 0.0
    checks = [
        {"label": f"Precision at least {floor:.0%}", "ok": precision >= floor, "now": f"{precision:.0%}"},
        {"label": f"Legitimate work interrupted at most {ceiling} a week",
         "ok": result["legitimate_per_week"] <= ceiling, "now": str(result["legitimate_per_week"])},
    ]
    if leak_cap is not None:
        checks.append({"label": f"Real leaks not matched: at most {leak_cap} in {DAYS} days",
                       "ok": result["missed"] <= leak_cap, "now": str(result["missed"])})
    if nxt != "tip":
        checks.append({"label": "Business owner who approves exceptions is named",
                       "ok": len(approver.strip()) >= 3, "now": approver.strip() or "nobody"})
    if nxt == "block":
        checks.append({"label": "Rollback trigger is written down",
                       "ok": len(rollback.strip()) >= 10, "now": rollback.strip() or "none"})
    return {"next": nxt, "next_name": STAGE_NAMES[nxt], "ready": all(c["ok"] for c in checks),
            "checks": checks, "result": result}


def suggest(policy_id: str, stage: str = "override") -> dict | None:
    """Exhaustive search of the small tuning space: passes the gate into `stage`, then fewest leaks missed."""
    floor, ceiling, leak_cap = GATES[stage]
    ids = [e["id"] for e in BY_ID[policy_id]["exceptions"]]
    subsets = [[x for i, x in enumerate(ids) if mask >> i & 1] for mask in range(2 ** len(ids))]
    best = None
    for conf in CONFIDENCE_LEVELS:
        for count in range(1, 11):
            for exc in subsets:
                cfg = {"min_count": count, "min_confidence": conf, "exceptions": exc}
                r = simulate(policy_id, cfg)
                if (r["precision"] or 0) < floor or r["legitimate_per_week"] > ceiling:
                    continue
                if leak_cap is not None and r["missed"] > leak_cap:
                    continue
                key = (r["missed"], r["false_positives"], len(exc), count, conf)
                if best is None or key < best[0]:
                    best = (key, cfg)
    return best[1] if best else None


def baseline(configs: dict[str, dict]) -> dict:
    """Coverage by channel and a roadmap ordered by real leaks still getting out."""
    rows = []
    for ch in CHANNELS:
        policy = next((p for p in POLICIES if p["channel"] == ch["id"]), None)
        if policy is None:
            rows.append({"channel": ch["name"], "policy": None, "stage": "No policy", "leaks": None,
                         "stopped": 0, "priority": ch["risk"] * 4,
                         "next": "Discover the data, then write an audit policy"})
            continue
        r = simulate(policy["id"], configs.get(policy["id"], {}))
        stage = r["config"]["stage"]
        stopped = r["caught"] if stage in ("override", "block") else 0
        open_leaks = r["leaks"] - stopped
        nxt = {"audit": "Tune, then show a policy tip", "tip": "Tune, then block with override",
               "override": "Review overrides, then block", "block": "Hand to operations"}[stage]
        rows.append({"channel": ch["name"], "policy": policy["id"], "stage": STAGE_NAMES[stage],
                     "leaks": r["leaks"], "stopped": stopped, "priority": ch["risk"] * open_leaks, "next": nxt})
    covered = sum(1 for r in rows if r["policy"])
    enforced = [r for r in rows if r["stage"] in (STAGE_NAMES["override"], STAGE_NAMES["block"])]
    leaks = sum(r["leaks"] or 0 for r in rows)
    return {
        "channels": len(rows), "covered": covered, "enforced": len(enforced), "leaks": leaks,
        "stopped": sum(r["stopped"] for r in rows),
        "rows": sorted(rows, key=lambda r: -r["priority"]),
    }
