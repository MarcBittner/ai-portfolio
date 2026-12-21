from .data import SCENARIOS, VERSIONS
from .engine import new_state, step


def run_scenario(sc: dict, version: str) -> dict:
    st, turns, unknown = new_state(sc.get("system_down", False)), [], []
    for text in sc["say"]:
        if st["outcome"]:
            break
        r = step(st, text, version)
        if r["intent"] == "unknown":
            unknown.append({"node": r["from"], "text": text})
        turns.append({"patient": text, "assistant": r["reply"], "intent": r["intent"], "node": r["from"]})
        st = r["state"]
    return {"id": sc["id"], "name": sc["name"], "expect": sc["expect"], "outcome": st["outcome"] or "unfinished",
            "pass": st["outcome"] == sc["expect"], "turns": turns, "unknown": unknown}


def run_version(version: str) -> dict:
    rows = [run_scenario(sc, version) for sc in SCENARIOS]
    booked = [r for r in rows if r["outcome"] == "booked"]
    n = len(rows)
    return {
        "version": version, "label": VERSIONS[version]["label"], "rows": rows,
        "pass_rate": round(sum(r["pass"] for r in rows) / n, 3),
        "fallback_rate": round(sum(r["outcome"] == "handoff_fallback" for r in rows) / n, 3),
        "avg_turns_booked": round(sum(len(r["turns"]) for r in booked) / len(booked), 2) if booked else None,
        "breakdowns": [{**u, "scenario": r["id"]} for r in rows for u in r["unknown"]],
    }


def ab() -> dict:
    a, b = run_version("v1"), run_version("v2")
    diff = [{"id": x["id"], "name": x["name"], "expect": x["expect"], "v1": x["outcome"], "v2": y["outcome"],
             "v1_pass": x["pass"], "v2_pass": y["pass"]} for x, y in zip(a["rows"], b["rows"], strict=True)]
    return {"v1": {k: v for k, v in a.items() if k != "rows"}, "v2": {k: v for k, v in b.items() if k != "rows"},
            "scenarios": diff, "regressions": [d["id"] for d in diff if d["v1_pass"] and not d["v2_pass"]],
            "fixed": [d["id"] for d in diff if not d["v1_pass"] and d["v2_pass"]]}
