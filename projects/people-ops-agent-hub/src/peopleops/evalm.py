"""Score an agent version against the decisions people actually made, and gate an upgrade."""

from __future__ import annotations

from . import agents, data


def auc(pairs: list[tuple[int, bool]]) -> float:
    pos = [s for s, y in pairs if y]
    neg = [s for s, y in pairs if not y]
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def run(version: str) -> dict:
    rows = []
    for c in data.CANDIDATES:
        r = agents.screen(c["id"], version)
        rows.append({"candidate": c["id"], "name": c["name"], "score": r["score"], "advance": r["advance"], "decision": c["decision"]})
    agree = sum(r["advance"] == (r["decision"] == "hired") for r in rows)
    return {"version": version, "n": len(rows), "agreement": round(agree / len(rows), 3),
            "false_advance": [r["name"] for r in rows if r["advance"] and r["decision"] != "hired"],
            "missed_hire": [r["name"] for r in rows if not r["advance"] and r["decision"] == "hired"],
            "auc": round(auc([(r["score"], r["decision"] == "hired") for r in rows]), 3), "rows": rows}


def compare(current: str, candidate: str) -> dict:
    a, b = run(current), run(candidate)
    ok = b["auc"] >= a["auc"] and b["agreement"] >= a["agreement"] and len(b["false_advance"]) <= len(a["false_advance"])
    return {"current": a, "candidate": b, "gate": ok,
            "verdict": f"{candidate} may replace {current}" if ok else f"{candidate} is worse than {current} on real decisions: keep {current}"}
