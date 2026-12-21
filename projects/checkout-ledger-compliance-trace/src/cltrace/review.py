from __future__ import annotations

RULES = [
    ("no-idempotency", ("idempotency", "dedupe", "dedup"), True, "Retries and duplicate deliveries are normal in an at-least-once queue. Without a key a customer can be charged twice.", "Key the write on a caller-supplied id and store the request fingerprint."),
    ("skip-audit", ("audit", "log"), True, "Regulators ask who did what and when. A trail you can edit is not evidence.", "Append hash-chained entries from every service, including refusals."),
    ("sync-chain", ("synchronous", "inline", "direct call"), False, "A checkout that waits on the ledger fails whenever the ledger is down.", "Publish an event and post to the ledger asynchronously; dead-letter and replay."),
    ("big-bang", ("big bang", "rewrite all", "all at once"), False, "A migration of every service at once has no rollback and no way to compare results.", "Strangle one path at a time behind a flag and reconcile old against new."),
    ("no-approver", ("approval", "second approver", "four-eyes"), True, "Money movement above a limit needs a second person.", "Keep the approver check in the domain rule, not only in the UI."),
]


def review(change: str, removes: list[str]) -> dict:
    text = change.lower()
    findings = []
    for rid, words, is_removal, why, fix in RULES:
        hit = any(w in text for w in words)
        if is_removal and (rid in removes or (hit and any(t in text for t in ("remove", "drop", "skip", "disable")))):
            findings.append({"rule": rid, "severity": "block", "why": why, "suggestion": fix})
        elif not is_removal and hit:
            findings.append({"rule": rid, "severity": "warn", "why": why, "suggestion": fix})
    verdict = "block" if any(f["severity"] == "block" for f in findings) else ("discuss" if findings else "ok")
    return {"verdict": verdict, "findings": findings}
