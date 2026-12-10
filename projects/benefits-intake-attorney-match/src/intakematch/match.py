"""Lawyer matching, plus the replay that decides whether a new ranking may ship."""

import math

from .data import FIRMS, MATCHERS


def rank(state: str, stage: str, condition: str, version: str = "v1", load: dict | None = None) -> list[dict]:
    w = MATCHERS[version]
    load = load or {}
    out = []
    for f in FIRMS:
        left = f["capacity"] - load.get(f["id"], 0)
        blocked = []
        if state not in f["states"]:
            blocked.append(f"not licensed in {state}")
        stages = f["stages"] + (["appeal"] if w.get("in_house_appeals") and f["id"] == "F5" else [])
        if stage not in stages:
            blocked.append(f"does not take {stage} cases")
        if w["respect_capacity"] and left <= 0:
            blocked.append("no open slots")
        fit = 1.0 if condition in f["conditions"] else 0.0
        speed = max(0.0, 1 - (f["reply"] - 1) / 6)
        parts = {"past wins": round(w["w_win"] * f["win"], 1), "condition fit": round(w["w_fit"] * fit, 1), "reply speed": round(w["w_speed"] * speed, 1)}
        out.append({"id": f["id"], "name": f["name"], "score": round(sum(parts.values()), 1), "parts": parts, "blocked": blocked, "open_slots": left, "win": f["win"], "reply_days": f["reply"]})
    return sorted(out, key=lambda r: (bool(r["blocked"]), -r["score"], r["id"]))


def replay_cases() -> list[tuple[str, str, str]]:
    states = ["CA", "TX", "NY", "AZ", "NJ"]
    conds = ["spine", "cardiac", "neuro", "mental", "cancer", "other"]
    return [(states[i % 5], "appeal" if i % 3 else "initial", conds[(i * 5 + i // 6) % 6]) for i in range(60)]


def replay(version: str) -> dict:
    by_id = {f["id"]: f for f in FIRMS}
    load: dict[str, int] = {}
    wins, replies, unmatched, overflow = [], [], 0, 0
    for state, stage, cond in replay_cases():
        top = rank(state, stage, cond, version, load)[0]
        if top["blocked"]:
            unmatched += 1
            continue
        f = by_id[top["id"]]
        load[f["id"]] = load.get(f["id"], 0) + 1
        if load[f["id"]] > f["capacity"]:
            overflow += 1
        wins.append(f["win"])
        replies.append(f["reply"])
    n = max(len(wins), 1)
    return {
        "version": version,
        "label": MATCHERS[version]["label"],
        "cases": len(replay_cases()),
        "expected_wins": round(math.fsum(wins), 1),
        "avg_reply_days": round(sum(replies) / n, 2),
        "over_capacity": overflow,
        "unmatched": unmatched,
    }


def gate(candidate: str, baseline: str = "v1") -> dict:
    b, c = replay(baseline), replay(candidate)
    checks = [
        {"name": "no client sent to a firm with no open slot", "ok": c["over_capacity"] == 0, "detail": f"{c['over_capacity']} over capacity"},
        {"name": "expected number of clients who win does not drop", "ok": c["expected_wins"] >= b["expected_wins"], "detail": f"{b['expected_wins']} → {c['expected_wins']}"},
        {"name": "first reply slows by no more than half a day", "ok": c["avg_reply_days"] <= b["avg_reply_days"] + 0.5, "detail": f"{b['avg_reply_days']} → {c['avg_reply_days']} days"},
        {"name": "no more clients left unmatched", "ok": c["unmatched"] <= b["unmatched"], "detail": f"{b['unmatched']} → {c['unmatched']}"},
    ]
    return {"baseline": b, "candidate": c, "checks": checks, "ship": all(x["ok"] for x in checks)}
