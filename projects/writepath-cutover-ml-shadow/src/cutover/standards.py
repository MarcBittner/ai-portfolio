"""Shared reference pattern for squad services: what every service manifest must declare."""

from __future__ import annotations

REQUIRED = {
    "health_endpoint": "GET /health returns 200",
    "structured_logs": "JSON logs with a correlation id",
    "slo": "an availability and latency SLO with an alert",
    "trace_propagation": "trace context passed on every outbound call",
    "ci_pipeline": "lint, tests and image build on every push",
    "canary_deploy": "progressive rollout with automatic rollback",
    "contract_tests": "consumer contract tests for each API it serves",
}

SQUADS = {
    "rating-squad": {"health_endpoint": True, "structured_logs": True, "slo": True,
                     "trace_propagation": True, "ci_pipeline": True, "canary_deploy": True,
                     "contract_tests": True},
    "invoice-ingest-squad": {"health_endpoint": True, "structured_logs": True, "slo": False,
                             "trace_propagation": False, "ci_pipeline": True,
                             "canary_deploy": False, "contract_tests": True},
    "payments-squad": {"health_endpoint": True, "structured_logs": False, "slo": False,
                       "trace_propagation": False, "ci_pipeline": False,
                       "canary_deploy": False, "contract_tests": False},
}


def check(manifest: dict) -> dict:
    gaps = [{"rule": k, "needs": v} for k, v in REQUIRED.items() if not manifest.get(k)]
    return {"pass": not gaps, "met": len(REQUIRED) - len(gaps), "of": len(REQUIRED), "gaps": gaps}


def all_squads() -> dict:
    return {name: check(m) | {"manifest": m} for name, m in SQUADS.items()}
