"""Synthetic labelled corpus: 60 AI-written engineering documents, 4 slices.

Documents are rendered from templates with seeded defects. Human labels are the
defect types injected, so the corpus is generated once and frozen in cases.json.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

SLICES = ("design_doc", "api_spec", "migration_plan", "runbook")
CASES_FILE = Path(__file__).parent / "cases.json"

VAGUE = ["as needed", "appropriate", "etc.", "various", "should be fine",
         "in a timely manner", "as required", "where possible", "robust", "seamless"]

FALSE_CLAIMS = {
    "design_doc": [
        "Kafka guarantees global ordering across all partitions of a topic.",
        "UUID v4 values are sortable by creation time, so we use them as the cursor.",
        "Redis persists every write to disk by default, so the cache doubles as the store.",
        "Terminating TLS at the load balancer removes the need for service authentication.",
    ],
    "api_spec": [
        "PUT is not idempotent, so clients must never retry it.",
        "A 404 status is returned for validation errors on the request body.",
        "Bearer tokens are safe to pass in the query string because TLS hides the URL.",
        "Pagination by offset stays consistent while rows are inserted.",
    ],
    "migration_plan": [
        "Logical replication copies sequences automatically, so no extra step is needed.",
        "DNS changes propagate instantly once the record is updated.",
        "Row counts matching on both sides proves the data is identical.",
        "Dropping an index on a large table never takes a lock.",
    ],
    "runbook": [
        "Restarting a pod always clears a memory leak permanently.",
        "A failed health check means the node is down, so drain it at once.",
        "Deleting the lock file is always safe while the job is running.",
        "Scaling to zero replicas keeps in-flight requests alive.",
    ],
}

SERVICES = ["orders", "billing", "inventory", "notifications", "search", "profiles",
            "payments", "scheduler", "reports", "catalog", "shipping", "ledger",
            "sessions", "audit", "pricing"]
STORES = ["Postgres", "DynamoDB", "MySQL", "Cassandra", "MongoDB"]
BUSES = ["Kafka", "SQS", "RabbitMQ", "Pub/Sub"]

PLAN = {
    "design_doc": [
        [], [], [], [], [], [],
        ["slo_mismatch"], ["undefined_reference"], ["missing_section"], ["vague_language"],
        ["run_on_sentence"], ["false_claim"], ["slo_mismatch", "vague_language"],
        ["false_claim", "missing_section"], ["undefined_reference", "run_on_sentence"],
    ],
    "api_spec": [
        [], [], [], [], [],
        ["endpoint_mismatch"], ["bad_status_code"], ["missing_section"], ["vague_language"],
        ["run_on_sentence"], ["false_claim"], ["false_claim"], ["endpoint_mismatch", "bad_status_code"],
        ["false_claim", "vague_language"], ["missing_section", "run_on_sentence"],
    ],
    "migration_plan": [
        [], [], [], [], [], [], [],
        ["count_mismatch"], ["duration_mismatch"], ["undefined_reference"],
        ["missing_section"], ["false_claim"],
        ["count_mismatch", "duration_mismatch"], ["missing_section", "false_claim"],
        ["undefined_reference", "vague_language"],
    ],
    "runbook": [
        [], [], [], [], [], [],
        ["count_mismatch"], ["undefined_reference"], ["missing_section"], ["vague_language"],
        ["run_on_sentence"], ["false_claim"], ["count_mismatch", "undefined_reference"],
        ["missing_section", "vague_language"], ["false_claim", "run_on_sentence"],
    ],
}
# Clean documents that look like defects to a naive check (borderline vagueness,
# a true statement next to a known false one, a valid reference).
BORDERLINE = {"design_doc": {2, 4, 5}, "api_spec": {1, 3}, "migration_plan": {2, 5, 6},
              "runbook": {3, 4}}

NUM_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
             7: "seven", 8: "eight", 9: "nine", 10: "ten"}
RUN_ON = ("The rollout touches the {svc} service and its consumers and the batch jobs that "
          "read from it and the dashboards that chart it and the alerts that page the "
          "on-call engineer and every one of these must be reviewed before anything ships.")


def _vague(rng: random.Random, n: int) -> str:
    picks = rng.sample(VAGUE, n)
    return "Operations are handled " + ", ".join(picks[:-1]) + " and " + picks[-1] + "."


def _design(rng, svc, defects, borderline, i):
    store, bus = rng.choice(STORES), rng.choice(BUSES)
    slo = rng.choice([150, 200, 250, 300])
    slo2 = slo + 150 if "slo_mismatch" in defects else slo
    ref = ""
    if "undefined_reference" in defects:
        ref = ' For retention rules see section "Data retention".'
    elif borderline:
        ref = ' For failure modes see section "Risks".'
    summary = (f"The {svc} service needs a faster read path. This document proposes a "
               f"cache in front of {store}.")
    if "run_on_sentence" in defects:
        summary += " " + RUN_ON.format(svc=svc)
    lines = [f"# Design: {svc} read cache", "## Summary", summary, "## Goals",
             f"- Target p99 latency: {slo}ms at {rng.choice([500, 800, 1200])} requests per second.",
             f"- Keep infrastructure cost under ${rng.choice([900, 1500, 2400])} per month.",
             "## Architecture",
             f"The {svc} service reads from {store} and publishes change events to {bus}.{ref}"]
    if "false_claim" in defects:
        lines.append(rng.choice(FALSE_CLAIMS["design_doc"]))
    if borderline:
        lines.append("Kafka orders events within a partition only, so we key by account.")
    if "vague_language" in defects:
        lines.append(_vague(rng, 5))
    elif borderline:
        lines.append(_vague(rng, 2))
    lines += ["## Capacity", f"The load test budget for p99 latency is {slo2}ms."]
    if "missing_section" not in defects:
        lines += ["## Alternatives",
                  f"We considered a read replica and rejected it because lag reached "
                  f"{rng.choice([4, 9, 15])} seconds."]
    lines += ["## Risks", f"- A cold cache sends full load to {store} after a restart."]
    return "\n".join(lines)


def _api(rng, svc, defects, borderline, i):
    res = svc
    overview = [f"GET /{res}", f"POST /{res}", f"DELETE /{res}/{{id}}"]
    table = list(overview)
    if "endpoint_mismatch" in defects:
        if rng.random() < 0.5:
            overview.append(f"PATCH /{res}/{{id}}")
        else:
            table.append(f"PUT /{res}/{{id}}")
    lines = [f"# API: {res} service", "## Overview", "Endpoints: " + ", ".join(overview)]
    drop_auth = "missing_section" in defects and i % 2 == 0
    drop_errors = "missing_section" in defects and not drop_auth
    if not drop_auth:
        lines += ["## Authentication", "All requests carry a bearer token issued by the identity provider."]
    lines.append("## Endpoints")
    for ep in table:
        method = ep.split()[0]
        code = {"GET": 200, "POST": 201, "DELETE": 204, "PUT": 200, "PATCH": 200}[method]
        if "bad_status_code" in defects and method == "DELETE":
            code = 201
        lines += [f"### {ep}", f"Returns: {code} with the {res} payload."]
    if "run_on_sentence" in defects:
        lines.append(RUN_ON.format(svc=svc))
    if "false_claim" in defects:
        lines.append(rng.choice(FALSE_CLAIMS["api_spec"]))
    if borderline:
        lines.append("PUT is idempotent, so clients may retry it after a timeout.")
    if "vague_language" in defects:
        lines.append(_vague(rng, 5))
    elif borderline:
        lines.append(_vague(rng, 2))
    if not drop_errors:
        lines += ["## Errors", "Errors use a JSON body with a code and a message. Validation failures return 422."]
    return "\n".join(lines)


def _migration(rng, svc, defects, borderline, i):
    src, dst = rng.sample(STORES, 2)
    n = rng.choice([3, 4])
    downs = [0] + [rng.choice([1, 2, 3]) for _ in range(n - 2)] + [rng.choice([4, 6, 8])]
    names = [f"Provision {dst} and start replication", "Backfill historical rows",
             "Dual-write from the service", f"Cut reads over to {dst}"][:n - 1]
    names.append(f"Cut writes over to {dst}")
    stated_n = n + rng.choice([-1, 1]) if "count_mismatch" in defects else n
    stated_d = sum(downs) + (rng.choice([7, 12]) if "duration_mismatch" in defects else 0)
    lines = [f"# Migration plan: {svc} from {src} to {dst}", "## Overview",
             f"This migration moves {svc} in {NUM_WORDS[stated_n]} phases with a total "
             f"downtime of {stated_d} minutes.", "## Phases"]
    for k in range(n):
        lines.append(f"- Phase {k + 1}: {names[k]} (downtime: {downs[k]} min)")
    if "undefined_reference" in defects:
        lines.append(f"If a check fails during cutover, repeat Phase {n + 2} and see Phase {n + 2}.")
    elif borderline:
        lines.append("If a check fails during cutover, see Phase 1 and start again.")
    if "false_claim" in defects:
        lines.append(rng.choice(FALSE_CLAIMS["migration_plan"]))
    if borderline:
        lines.append("Logical replication does not copy sequences, so we sync them by script.")
    if "vague_language" in defects:
        lines.append(_vague(rng, 5))
    elif borderline:
        lines.append(_vague(rng, 2))
    drop_rollback = "missing_section" in defects and i % 2 == 0
    drop_validation = "missing_section" in defects and not drop_rollback
    if not drop_rollback:
        lines += ["## Rollback", f"If validation fails, point {svc} back to {src} and stop replication."]
    if not drop_validation:
        lines += ["## Validation", "Compare row counts and checksums for every table before cutover."]
    return "\n".join(lines)


def _runbook(rng, svc, defects, borderline, i):
    n = rng.choice([4, 5])
    steps = [f"Check the {svc} dashboard for an error rate above 5 percent.",
             f"Restart the {svc} workers with `kubectl rollout restart deploy/{svc}`.",
             "Confirm that new pods report ready.",
             f"Re-run the failed {svc} jobs from the queue console.",
             "Post the outcome in the incident channel."][:n]
    extra = "undefined_reference" in defects or borderline
    total = n + 1 if extra else n
    stated = total + rng.choice([-1, 1]) if "count_mismatch" in defects else total
    lines = [f"# Runbook: {svc} error spike", "## Overview",
             f"This runbook has {NUM_WORDS[stated]} steps for restoring {svc}.", "## Steps"]
    for k, s in enumerate(steps, 1):
        lines.append(f"{k}. {s}")
    if "undefined_reference" in defects:
        lines.append(f"{n + 1}. If the pods fail to start, go back to step {n + 3}.")
    elif borderline:
        lines.append(f"{n + 1}. If the pods fail to start, go back to step 2.")
    if "run_on_sentence" in defects:
        lines.append(RUN_ON.format(svc=svc))
    if "false_claim" in defects:
        lines.append(rng.choice(FALSE_CLAIMS["runbook"]))
    if borderline:
        lines.append("A failed health check can also mean a slow start, so wait two minutes first.")
    if "vague_language" in defects:
        lines.append(_vague(rng, 5))
    elif borderline:
        lines.append(_vague(rng, 2))
    drop_ver = "missing_section" in defects and i % 2 == 0
    drop_esc = "missing_section" in defects and not drop_ver
    if not drop_ver:
        lines += ["## Verification", "Confirm the error rate stays below 1 percent for 10 minutes."]
    if not drop_esc:
        lines += ["## Escalation", "Page the platform on-call if the error rate has not dropped after step 3."]
    return "\n".join(lines)


BUILDERS = {"design_doc": _design, "api_spec": _api,
            "migration_plan": _migration, "runbook": _runbook}


def render(slice_: str, defects: list[str], seed: int, borderline: bool = False, i: int = 0) -> str:
    rng = random.Random(seed)
    return BUILDERS[slice_](rng, rng.choice(SERVICES), defects, borderline, i)


def build_cases() -> list[dict]:
    cases = []
    for si, sl in enumerate(SLICES):
        for i, defects in enumerate(PLAN[sl]):
            seed = 1000 * (si + 1) + i
            border = i in BORDERLINE[sl]
            cases.append({
                "id": f"{sl[:3]}-{i + 1:02d}", "slice": sl,
                "text": render(sl, defects, seed, border, i),
                "defects": sorted(defects),
                "verdict": "revise" if defects else "accept",
                "borderline": border,
            })
    return cases


def load_cases() -> list[dict]:
    return json.loads(CASES_FILE.read_text())


if __name__ == "__main__":
    CASES_FILE.write_text(json.dumps(build_cases(), indent=1) + "\n")
    print(f"wrote {CASES_FILE}")
