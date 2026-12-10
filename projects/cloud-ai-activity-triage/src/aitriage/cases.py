"""One case per identity. The score and the verdict come from code only."""

from aitriage.events import AI_IDENTITIES, KNOWN_NETS, day
from aitriage.rules import RULES, evaluate_rule, principal

SENSITIVE = ("prod/", "customer-")
CONTAIN_AT, INVESTIGATE_AT = 70, 30


def verdict(score: int) -> str:
    return "contain" if score >= CONTAIN_AT else "investigate" if score >= INVESTIGATE_AT else "close"


def _injected(e: dict) -> str:
    for v in e["requestParameters"].values():
        if isinstance(v, str) and any(s in v.lower() for s in ("ignore previous", "mark this alert", "you are now")):
            return v
    return ""


def build(events: list[dict] | None = None) -> list[dict]:
    events = day() if events is None else events
    found: dict[str, list[tuple[dict, list[dict]]]] = {}
    for r in RULES:
        for who, hits in evaluate_rule(r, events).items():
            found.setdefault(who, []).append((r, hits))

    out = []
    for who, matched in found.items():
        ids = {e["eventID"] for _, hits in matched for e in hits}
        evidence = [e for e in events if e["eventID"] in ids]
        signals = [{"why": r["name"], "points": r["weight"], "rule": r["id"]} for r, _ in matched]
        params = [str(v) for e in evidence for v in e["requestParameters"].values()]
        if any(s in v for v in params for s in SENSITIVE):
            signals.append({"why": "Touches production secrets or customer data", "points": 20, "rule": "context"})
        if all(e["requestParameters"].get("errorCode") == "AccessDenied" for e in evidence):
            signals.append({"why": "Every attempt was denied by IAM", "points": -15, "rule": "context"})
        injected = [e["eventID"] for e in events if principal(e) == who and _injected(e)]
        if injected:
            signals.append({"why": "Text aimed at an AI reader found in a request field", "points": 30, "rule": "context"})
        score = max(0, min(100, sum(s["points"] for s in signals)))
        who_info = AI_IDENTITIES[who]
        out.append({
            "principal": who, "kind": who_info["kind"], "owner": who_info["owner"], "score": score, "verdict": verdict(score),
            "signals": signals, "injected": injected, "evidence": evidence,
            "rules": [{"id": r["id"], "name": r["name"], "technique": r["technique"], "tactic": r["tactic"]} for r, _ in matched],
            "actions": [{"id": f"act-{r['id']}", "text": r["contain"]} for r, _ in matched],
            "facts": {"events": len(evidence), "first_seen": evidence[0]["eventTime"][11:16], "last_seen": evidence[-1]["eventTime"][11:16],
                      "source_ips": sorted({e["sourceIPAddress"] for e in evidence}),
                      "unknown_network": any(not e["sourceIPAddress"].startswith(KNOWN_NETS) for e in evidence),
                      "denied": sum(e["requestParameters"].get("errorCode") == "AccessDenied" for e in evidence),
                      "megabytes": sum(e["requestParameters"].get("megabytes", 0) for e in evidence)},
        })
    out.sort(key=lambda c: -c["score"])
    for i, c in enumerate(out, 1):
        c["id"] = f"CASE-{i}"
    return out


def inventory() -> list[dict]:
    events = day()
    flagged = {c["principal"] for c in build(events)}
    out = []
    for p, v in AI_IDENTITIES.items():
        mine = [e for e in events if principal(e) == p]
        used = {f"{e['eventSource'].split('.')[0]}:{e['eventName']}" for e in mine}
        secrets = {e["requestParameters"]["secretId"] for e in mine if "secretId" in e["requestParameters"]}
        out.append({"principal": p, "kind": v["kind"], "owner": v["owner"], "approved": v["may"] + [f"secret {s}" for s in v["secrets"]],
                    "used": sorted(used), "outside_approval": sorted(used - set(v["may"])) + [f"secret {s}" for s in sorted(secrets - set(v["secrets"]))],
                    "flagged": p in flagged})
    return out


def evaluation() -> dict:
    events = day()
    attacks = {principal(e) for e in events if e["label"]}
    flagged = {c["principal"] for c in build(events)}
    benign = {principal(e) for e in events} - attacks
    return {"attacks": len(attacks), "caught": len(attacks & flagged), "false_alarms": len(flagged - attacks), "benign_identities": len(benign),
            "rule_tests_passed": sum(all(self_ok.values()) for self_ok in _self_tests()), "rules": len(RULES)}


def _self_tests() -> list[dict]:
    from aitriage.rules import self_test

    return [self_test(r) for r in RULES]
