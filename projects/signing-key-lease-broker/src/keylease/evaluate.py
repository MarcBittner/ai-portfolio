"""Hand-labelled access decisions: every service against every key, plus TTL and quarantine cases."""
from __future__ import annotations

from keylease.broker import POLICY, Broker, decide

# Anything not listed here must be denied.
EXPECTED = {
    ("tx-sender-1", "fee-payer"): "allow",
    ("tx-sender-2", "fee-payer"): "allow",
    ("webhook-worker", "webhook-hmac"): "allow",
    ("ci-runner", "release-sign"): "needs_approval",
}


def evaluate() -> dict:
    rows = []
    for s in POLICY["services"]:
        for k in POLICY["keys"]:
            want = EXPECTED.get((s, k), "deny")
            rows.append(("access matrix", f"{s} -> {k}", want, decide(s, k, 60)["decision"]))
    for s, k in EXPECTED:
        cap = POLICY["keys"][k]["max_ttl_s"]
        rows.append(("ttl cap", f"{s} asks for a day", str(cap), str(decide(s, k, 86400)["ttl_s"])))
        rows.append(("quarantine", f"{s} after revoke", "deny", decide(s, k, 60, frozenset({s}))["decision"]))
    for s in ("tx-sender-1", "tx-sender-2", "webhook-worker", "ci-runner"):
        rows.append(("revoke drill", f"drill on {s}", "pass", "pass" if Broker().revoke_drill(s)["passed"] else "fail"))
    classes = {}
    for cls, name, want, got in rows:
        c = classes.setdefault(cls, {"class": cls, "n": 0, "pass": 0, "misses": []})
        c["n"] += 1
        if want == got:
            c["pass"] += 1
        else:
            c["misses"].append(f"{name}: wanted {want}, got {got}")
    passed = sum(c["pass"] for c in classes.values())
    return {"classes": list(classes.values()), "passed": passed, "total": len(rows), "ok": passed == len(rows)}


if __name__ == "__main__":
    r = evaluate()
    for c in r["classes"]:
        print(f"{c['class']:15} {c['pass']}/{c['n']}", *c["misses"])
    raise SystemExit(0 if r["ok"] else 1)
