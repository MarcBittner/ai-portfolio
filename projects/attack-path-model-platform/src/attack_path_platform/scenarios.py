"""Four nightly scoring batches: two pipeline faults, one real shift, one quiet night."""

from __future__ import annotations

from dataclasses import replace

from . import data

CHANGE_LOG = (
    ("CHG-101", "vuln-scanner upgraded; severity now exported on a 0-100 scale"),
    ("CHG-102", "credential-collector service account password rotated; collector not restarted"),
    ("CHG-103", "new cloud account onboarded to scanning (many internet-facing hosts)"),
    ("CHG-104", "dashboard colour theme updated"),
)

SCENARIOS = {
    "quiet": {"title": "Quiet night", "truth": "healthy", "change": None},
    "scanner": {"title": "Scanner upgrade", "truth": "pipeline_fault", "change": "CHG-101"},
    "collector": {"title": "Collector stopped", "truth": "pipeline_fault", "change": "CHG-102"},
    "cloud": {"title": "New cloud account", "truth": "real_shift", "change": "CHG-103"},
}


def batch(name: str, seed: int = 31):
    share = 0.85 if name == "cloud" else 0.2
    events, examples = data.build(400, seed=seed, first_path=50_000, cloud_share=share)
    if name == "scanner":
        events = [replace(e, value=e.value * 10) if e.kind == "max_cvss" else e for e in events]
    if name == "collector":
        scored_on = {x.path: x.day for x in examples}
        events = [replace(e, day=e.day - 14)
                  if e.kind == "exposed_creds" and e.day <= scored_on[e.path] else e
                  for e in events]
    return events, examples
