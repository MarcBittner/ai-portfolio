"""Warn/block policy: exploitability, exposure and compensating controls decide; the check's rollout mode caps the effect."""
from __future__ import annotations

import math
from typing import Any

from . import data

SEV = {"critical": 4, "high": 3, "medium": 2, "low": 1}
MODE_ORDER = ["report-only", "warn", "block"]


def tier(f: dict[str, Any]) -> tuple[str, list[str]]:
    score = SEV[f["severity"]]
    why = [f"severity {f['severity']} = {score}"]
    if f["exploitable"]:
        score += 1
        why.append("exploitable in this code: +1")
    if f["exposure"] == "internet":
        score += 1
        why.append("internet-facing: +1")
    comp = len(f.get("compensating") or [])
    if comp:
        score -= comp
        why.append(f"{comp} compensating control(s) ({', '.join(f['compensating'])}): -{comp}")
    if f["check"] == "secrets" and f["severity"] in ("critical", "high") and not f.get("compensating"):
        why.append("live secret: always block-worthy")
        return "block", why
    want = "block" if score >= 5 else "warn" if score >= 4 else "none"
    why.append(f"score {score} -> {'block-worthy' if want == 'block' else 'warn-worthy' if want == 'warn' else 'no action'}")
    return want, why


def decide(f: dict[str, Any], modes: dict[str, str]) -> dict[str, Any]:
    want, why = tier(f)
    mode = modes[f["check"]]
    if want == "none":
        action = "pass"
    elif mode == "report-only":
        action = "report"
    elif mode == "warn":
        action = "warn"
    else:
        action = want
    return {"action": action, "wanted": want, "mode": mode, "reasons": why}


def simulate(modes: dict[str, str], builds: list[dict[str, Any]] | None = None, suppress: frozenset[str] = frozenset()) -> dict[str, Any]:
    builds = builds if builds is not None else data.builds()
    builds = [{**b, "hits": [h for h in b["hits"] if h["rule"] not in suppress]} for b in builds]
    blocked = false_blocks = caught = missed = warned = 0
    rules: dict[str, int] = {}
    for b in builds:
        decisions = [(h, decide({**h, "check": h["check"]}, modes)) for h in b["hits"]]
        blocking = [h for h, d in decisions if d["action"] == "block"]
        if blocking:
            blocked += 1
            if all(h["false_positive"] for h in blocking):
                false_blocks += 1
                for h in blocking:
                    rules[f"{h['check']}/{h['rule']}"] = rules.get(f"{h['check']}/{h['rule']}", 0) + 1
            else:
                caught += 1
        elif any(d["action"] == "warn" for _, d in decisions):
            warned += 1
        if any(tier(h)[0] == "block" and not h["false_positive"] for h in b["hits"]) and not blocking:
            missed += 1
    in_path = math.fsum(m for c, m in data.CHECK_MINUTES.items() if modes[c] != "report-only")
    delay = in_path + (false_blocks * data.RERUN_MINUTES) / len(builds)
    return {"builds": len(builds), "blocked": blocked, "false_blocks": false_blocks, "true_blocks": caught, "missed_real_risk": missed,
            "warned": warned, "false_block_rate": round(false_blocks / len(builds), 3), "avg_delay_min": round(delay, 1),
            "noisiest_rules": sorted(rules.items(), key=lambda kv: -kv[1])[:3]}


GATE = {"max_false_block_rate": 0.03, "max_delay_increase_min": 2.0}


def promote(check: str, to: str, modes: dict[str, str] | None = None, suppress: frozenset[str] = frozenset()) -> dict[str, Any]:
    cur = dict(modes or data.MODES)
    new = {**cur, check: to}
    a, b = simulate(cur), simulate(new, suppress=suppress)
    ok_fb = b["false_block_rate"] <= GATE["max_false_block_rate"]
    ok_delay = b["avg_delay_min"] - a["avg_delay_min"] <= GATE["max_delay_increase_min"]
    gain = b["true_blocks"] - a["true_blocks"]
    if to == cur[check]:
        verdict, reason = "no change", "already in that mode"
    elif MODE_ORDER.index(to) < MODE_ORDER.index(cur[check]):
        verdict, reason = "ok to relax", "moving back toward report-only never adds false blocks"
    elif ok_fb and ok_delay:
        verdict, reason = "promote", f"{b['false_blocks']} false blocks in {b['builds']} builds and {b['avg_delay_min'] - a['avg_delay_min']:+.1f} min per build are inside the gate; {gain} more real-risk builds stopped"
    else:
        bad = []
        if not ok_fb:
            bad.append(f"false-block rate {b['false_block_rate']:.1%} is above {GATE['max_false_block_rate']:.0%}")
        if not ok_delay:
            bad.append(f"adds {b['avg_delay_min'] - a['avg_delay_min']:.1f} min per build (limit {GATE['max_delay_increase_min']})")
        verdict, reason = "stay and tune", "; ".join(bad)
    return {"check": check, "from": cur[check], "to": to, "before": a, "after": b, "suppressed": sorted(suppress), "verdict": verdict, "reason": reason, "gate": GATE}
