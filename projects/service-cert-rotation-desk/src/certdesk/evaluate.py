"""Labelled checks, reported per class. Runs offline: it scores the deterministic layer, not a model."""
from __future__ import annotations

from certdesk import diagnose, estate, scan

FINDINGS = {
    "ingest-api": {"expiring", "manual_renewal"},
    "entity-graph": {"expired", "manual_renewal"},
    "search-api": {"issuer_expires_first"},
    "report-export": {"issuer_expires_first", "lifetime_over_policy", "manual_renewal"},
    "customer-vault": {"expiring"},
    "billing": {"issuer_expires_first"},
    "legacy-feed": {"weak_key", "manual_renewal"},
    "alerting": {"issuer_expires_first"},
    "parser": {"expiring"},
    "web-edge": {"issuer_expires_first"},
    "analyst-notes": {"revoked", "issuer_expires_first"},
    "sandbox-detonator": set(),
}
TRIAGE = {"expired": "expired", "revoked": "revoked", "hostname": "hostname_mismatch", "red-herring": "not_certificate",
          "misleading": "not_certificate"}


def run() -> dict:
    world = estate.build()
    classes: dict[str, list[int]] = {}
    for name, want in FINDINGS.items():
        got = {f["code"] for f in scan.findings(world.services[name])}
        for code in scan.SEVERITY:
            if code in want or code in got:
                tally = classes.setdefault(code, [0, 0])
                tally[0] += (code in want) == (code in got)
                tally[1] += 1
    for sample, want in TRIAGE.items():
        log = diagnose.LOGS[sample]
        got = diagnose.verified_cause(diagnose.evidence(world, diagnose.target(world, log), log))
        tally = classes.setdefault(f"triage:{want}", [0, 0])
        tally[0] += got == want
        tally[1] += 1
    rows = [{"class": k, "passed": p, "total": t} for k, (p, t) in sorted(classes.items())]
    return {"rows": rows, "ok": all(r["passed"] == r["total"] for r in rows)}


if __name__ == "__main__":
    result = run()
    for r in result["rows"]:
        print(f"{r['class']:32} {r['passed']}/{r['total']}")
    raise SystemExit(0 if result["ok"] else 1)
