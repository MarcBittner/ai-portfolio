"""Design review of a money-moving service across layers and quality gates. Plain rules over declared facts."""

from __future__ import annotations

SEV = {"critical": 3, "high": 2, "medium": 1}
DAYS = {"critical": 3, "high": 2, "medium": 1}
LAYERS = ["Backend", "API", "Database", "Frontend", "Infrastructure", "Testing", "Security", "Observability"]


def _b(f, k):
    return bool(f.get(k))


def _headroom(f):
    peak = float(f.get("peak_rps") or 0)
    tested = float(f.get("load_tested_rps") or 0)
    return peak > 0 and tested >= 1.5 * peak


CHECKS = [
    (
        "idempotency",
        "Backend",
        "critical",
        "Money-moving calls are not idempotent",
        lambda f: _b(f, "idempotency_keys"),
        "idempotency_keys",
        "Every top-up and refund carries a client key; the first result is stored and replayed.",
        "What happens when the mobile client retries a refund after a timeout?",
        [],
    ),
    (
        "retry-dlq",
        "Backend",
        "high",
        "Failed posts have no retry with a dead-letter queue",
        lambda f: f.get("retry_policy") == "backoff+dlq",
        "retry_policy",
        "Bounded exponential backoff, then a dead-letter queue a person can drain.",
        "Who looks at a ledger post that failed five times?",
        ["idempotency"],
    ),
    (
        "double-entry",
        "Backend",
        "critical",
        "Ledger is not double-entry",
        lambda f: _b(f, "double_entry"),
        "double_entry",
        "Each movement is two entries that sum to zero; balances are derived, never edited.",
        "How is a wrong balance proven wrong?",
        [],
    ),
    (
        "api-contract",
        "API",
        "high",
        "No versioned API or error contract",
        lambda f: _b(f, "api_versioned") and _b(f, "error_contract"),
        "api_versioned/error_contract",
        "Versioned paths and one machine-readable error shape with retryable flag.",
        "How does a client know whether to retry?",
        [],
    ),
    (
        "rate-limits",
        "API",
        "medium",
        "No per-client rate limits",
        lambda f: _b(f, "rate_limits"),
        "rate_limits",
        "Token bucket per client and per account at the edge.",
        "What stops one partner from starving the rest?",
        [],
    ),
    (
        "write-path",
        "Database",
        "high",
        "Single primary with no write-scaling path",
        lambda f: f.get("write_path") in ("sharded", "single-primary-with-plan"),
        "write_path",
        "Shard key chosen up front (account id) or a written plan with the trigger load.",
        "At what write rate does the primary stop being enough?",
        [],
    ),
    (
        "migrations",
        "Database",
        "high",
        "Schema changes are applied by hand",
        lambda f: f.get("migrations") == "expand-contract",
        "migrations",
        "Expand, backfill, switch, contract; each step reversible and shipped separately.",
        "Can the previous release run against the new schema?",
        [],
    ),
    (
        "restore",
        "Database",
        "critical",
        "Backups never restored",
        lambda f: _b(f, "restore_tested"),
        "restore_tested",
        "A scheduled restore into a scratch instance with a row-count and balance check.",
        "When did anyone last restore, and how long did it take?",
        [],
    ),
    (
        "client-retry",
        "Frontend",
        "medium",
        "Client retries are not safe",
        lambda f: _b(f, "client_reuses_key"),
        "client_reuses_key",
        "The app reuses the same key on retry and shows a pending state until reconciled.",
        "Does a double tap create two top-ups?",
        ["idempotency"],
    ),
    (
        "multi-az",
        "Infrastructure",
        "high",
        "Single availability zone",
        lambda f: _b(f, "multi_az"),
        "multi_az",
        "Two zones for the service tier and a synchronous standby for the primary.",
        "What is lost when one zone goes away?",
        [],
    ),
    (
        "iac",
        "Infrastructure",
        "medium",
        "Infrastructure is not in code",
        lambda f: _b(f, "iac"),
        "iac",
        "Everything in version control, plan reviewed in the pull request.",
        "Can the stack be rebuilt from the repo?",
        [],
    ),
    (
        "rollout",
        "Infrastructure",
        "high",
        "Big-bang rollout",
        lambda f: f.get("rollout") in ("canary", "blue-green"),
        "rollout",
        "Canary by account cohort with automatic rollback on SLO burn.",
        "How is a bad release stopped at 1 %?",
        ["slo"],
    ),
    (
        "load-test",
        "Testing",
        "high",
        "Not load tested to 1.5x peak",
        _headroom,
        "peak_rps/load_tested_rps",
        "A load test at 1.5x the expected peak with the real mix of reads and writes.",
        "What did the last load test prove about the write path?",
        [],
    ),
    (
        "contract-tests",
        "Testing",
        "medium",
        "No contract tests between services",
        lambda f: _b(f, "contract_tests"),
        "contract_tests",
        "Consumer-driven contract tests in CI for the ledger and the payment gateway.",
        "What catches a field rename before release?",
        ["api-contract"],
    ),
    (
        "failure-injection",
        "Testing",
        "medium",
        "No failure injection",
        lambda f: _b(f, "failure_injection"),
        "failure_injection",
        "Kill the gateway, the queue and one zone in a staging run, and assert on balances.",
        "What happens to in-flight posts when the queue restarts?",
        ["retry-dlq"],
    ),
    (
        "authz",
        "Security",
        "critical",
        "No object-level authorization",
        lambda f: _b(f, "object_authz"),
        "object_authz",
        "Every account id is checked against the caller, in one shared policy.",
        "Can caller A read account B by changing an id?",
        [],
    ),
    (
        "pii",
        "Security",
        "high",
        "Personal data not encrypted at field level",
        lambda f: _b(f, "pii_encrypted"),
        "pii_encrypted",
        "Field-level encryption with keys in a managed key service, rotated.",
        "Who can read a name in a database dump?",
        [],
    ),
    (
        "supply-chain",
        "Security",
        "medium",
        "No dependency scan in CI",
        lambda f: _b(f, "dependency_scan"),
        "dependency_scan",
        "Scan and fail the build on high findings; pinned lockfile.",
        "How fast is a vulnerable library found?",
        [],
    ),
    (
        "slo",
        "Observability",
        "high",
        "No SLO",
        lambda f: _b(f, "slo_defined"),
        "slo_defined",
        "Availability and latency SLOs with an error budget that gates releases.",
        "How much failure is acceptable?",
        [],
    ),
    (
        "burn-alerts",
        "Observability",
        "high",
        "Alerts are on causes, not on SLO burn",
        lambda f: _b(f, "burn_alerts"),
        "burn_alerts",
        "Multi-window burn-rate alerts that page, plus a ticket alert for slow burn.",
        "Who is paged when the error budget is going?",
        ["slo"],
    ),
    (
        "tracing",
        "Observability",
        "medium",
        "No request tracing across services",
        lambda f: _b(f, "tracing"),
        "tracing",
        "One trace id from the app to the ledger post, in every log line.",
        "How long to find a lost top-up?",
        [],
    ),
    (
        "recon-metric",
        "Observability",
        "critical",
        "No reconciliation drift metric",
        lambda f: _b(f, "recon_metric"),
        "recon_metric",
        "Daily ledger-to-gateway difference exported as a metric with an alert at any non-zero value.",
        "How would the team know money is missing before a customer does?",
        ["double-entry"],
    ),
    (
        "runbook",
        "Observability",
        "medium",
        "No runbook for the top failure",
        lambda f: _b(f, "runbook"),
        "runbook",
        "A runbook for the dead-letter drain and the reconciliation break, rehearsed once.",
        "Can the on-call engineer act without the author?",
        [],
    ),
]
BY_ID = {c[0]: c for c in CHECKS}


def review(facts: dict) -> dict:
    findings = []
    layer_ok = {name: [0, 0] for name in LAYERS}
    for cid, layer, sev, title, passes, read, pattern, question, after in CHECKS:
        layer_ok[layer][1] += 1
        if passes(facts):
            layer_ok[layer][0] += 1
            continue
        findings.append(
            {
                "id": cid,
                "layer": layer,
                "severity": sev,
                "title": title,
                "read": read,
                "value": facts.get(read.split("/")[0]),
                "pattern": pattern,
                "question": question,
                "after": after,
            }
        )
    findings.sort(key=lambda f: (-SEV[f["severity"]], f["id"]))
    crit = sum(f["severity"] == "critical" for f in findings)
    high = sum(f["severity"] == "high" for f in findings)
    if crit or high >= 3:
        verdict = "HOLD"
    elif findings:
        verdict = "SHIP WITH CONDITIONS"
    else:
        verdict = "SHIP"
    total = len(CHECKS)
    return {
        "verdict": verdict,
        "checks_run": total,
        "score": total - len(findings),
        "findings": findings,
        "counts": {"critical": crit, "high": high, "medium": sum(f["severity"] == "medium" for f in findings)},
        "layers": [{"layer": n, "passed": v[0], "of": v[1]} for n, v in layer_ok.items()],
    }


def plan(facts: dict) -> dict:
    """Order the open findings so each follows the ones it depends on; the longest chain is the critical path."""
    open_ = {f["id"]: f for f in review(facts)["findings"]}
    done: dict[str, int] = {}

    def finish(cid: str) -> int:
        if cid in done:
            return done[cid]
        deps = [d for d in open_[cid]["after"] if d in open_]
        done[cid] = max((finish(d) for d in deps), default=0) + DAYS[open_[cid]["severity"]]
        return done[cid]

    for cid in open_:
        finish(cid)
    steps = sorted(open_.values(), key=lambda f: (done[f["id"]], -SEV[f["severity"]], f["id"]))
    out = [
        {
            "id": f["id"],
            "title": f["title"],
            "severity": f["severity"],
            "layer": f["layer"],
            "after": [d for d in f["after"] if d in open_],
            "finish_day": done[f["id"]],
        }
        for f in steps
    ]
    crit_days = max(done.values(), default=0)
    effort = sum(DAYS[f["severity"]] for f in open_.values())
    return {
        "steps": out,
        "critical_path_days": crit_days,
        "effort_days": effort,
        "parallel_lanes": round(effort / crit_days, 1) if crit_days else 0,
    }


BASE_OK = {
    "idempotency_keys": True,
    "retry_policy": "backoff+dlq",
    "double_entry": True,
    "api_versioned": True,
    "error_contract": True,
    "rate_limits": True,
    "write_path": "sharded",
    "migrations": "expand-contract",
    "restore_tested": True,
    "client_reuses_key": True,
    "multi_az": True,
    "iac": True,
    "rollout": "canary",
    "peak_rps": 800,
    "load_tested_rps": 1500,
    "contract_tests": True,
    "failure_injection": True,
    "object_authz": True,
    "pii_encrypted": True,
    "dependency_scan": True,
    "slo_defined": True,
    "burn_alerts": True,
    "tracing": True,
    "recon_metric": True,
    "runbook": True,
}
SAMPLES = [
    {
        "id": "v2-draft",
        "label": "Wallet top-up and refunds v2: first draft",
        "facts": {
            **BASE_OK,
            "idempotency_keys": False,
            "retry_policy": "backoff",
            "double_entry": False,
            "write_path": "single-primary",
            "migrations": "manual",
            "restore_tested": False,
            "client_reuses_key": False,
            "multi_az": False,
            "rollout": "big-bang",
            "load_tested_rps": 600,
            "contract_tests": False,
            "failure_injection": False,
            "object_authz": False,
            "slo_defined": False,
            "burn_alerts": False,
            "tracing": False,
            "recon_metric": False,
            "runbook": False,
            "rate_limits": False,
        },
    },
    {
        "id": "v2-revised",
        "label": "Wallet top-up and refunds v2: after the review round",
        "facts": {
            **BASE_OK,
            "write_path": "single-primary-with-plan",
            "failure_injection": False,
            "tracing": False,
            "runbook": False,
            "rate_limits": False,
            "contract_tests": False,
        },
    },
    {"id": "v2-final", "label": "Wallet top-up and refunds v2: ready to ship", "facts": dict(BASE_OK)},
]
