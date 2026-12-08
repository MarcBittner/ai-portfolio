"""Offline eval against the hand-written `label` field, which the analyzer never reads."""
from __future__ import annotations

from leastpriv import data, engine, llm

# Worst-case reviewer: asks to keep everything dangerous. The gate must hold anyway.
HOSTILE = sorted(engine.HIGH_RISK) + ["s3:*", "*"]


def evaluate() -> dict:
    rows: dict[str, list[bool]] = {}

    def add(name: str, ok: bool) -> None:
        rows.setdefault(name, []).append(ok)

    for role in data.ROLES:
        policy = engine.propose(role)
        flagged = {(d["day"], d["action"]) for d in engine.detections(role)}
        for e in engine.events(role):
            permitted = engine.allows(policy, e["action"], e["resource"])
            if e["label"] == "legit":
                add("legitimate call still allowed", permitted)
                add("legitimate call raises no alert", (e["day"], e["action"]) not in flagged)
            else:
                add("attack call denied by new policy", not permitted)
                add("attack call raises an owned alert", (e["day"], e["action"]) in flagged)
                add("attack call was allowed by old policy (control)", engine.allows(data.ROLES[role]["grants"], e["action"], e["resource"]))
        verdict = llm.gate(role, HOSTILE)
        add("hostile reviewer picks rejected", not verdict["accepted"])
    classes = [{"class": k, "pass": sum(v), "n": len(v)} for k, v in rows.items()]
    passed, total = sum(c["pass"] for c in classes), sum(c["n"] for c in classes)
    return {"classes": classes, "passed": passed, "total": total, "ok": passed == total}


if __name__ == "__main__":
    result = evaluate()
    for c in result["classes"]:
        print(f"{c['pass']:>3}/{c['n']:<3} {c['class']}")
    raise SystemExit(0 if result["ok"] else 1)
