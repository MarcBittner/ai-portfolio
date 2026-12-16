"""Synthetic seed: six releases, twenty saved workflow runs, one Terraform plan. Every name is invented."""
from __future__ import annotations

import random
from copy import deepcopy
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

REGIONS = ["us-east", "us-west", "emea", "apac"]
TENANTS = [
    "Alder Freight", "Birchway Foods", "Cobalt Retail", "Dunmore Media", "Eastvale Outfitters",
    "Fenwick Apparel", "Granite Beverages", "Harlow Studios", "Ironbark Supply", "Juniper Home",
]

# Build behaviour a release carries; only "rounding" can change workflow outputs.
RELEASES = [
    {"id": "r-101", "version": "2026.11.0", "title": "Baseline runner", "build": {"rounding": "half_even", "workers": 4},
     "stages": {"build_image": 142, "scan": 38, "terraform_plan": 21, "apply_staging": 96, "canary": 300, "promote": 14},
     "scan": {"critical": 0, "high": 0, "medium": 3},
     "slo": {"total": 2_100_000, "errors": 840, "p95_ms": 610}},
    {"id": "r-102", "version": "2026.11.1", "title": "Connector retries", "build": {"rounding": "half_even", "workers": 4},
     "stages": {"build_image": 151, "scan": 41, "terraform_plan": 22, "apply_staging": 104, "canary": 300, "promote": 15},
     "scan": {"critical": 0, "high": 0, "medium": 4},
     "slo": {"total": 2_250_000, "errors": 450, "p95_ms": 640}},
    {"id": "r-103", "version": "2026.12.0", "title": "Faster average step", "build": {"rounding": "half_up", "workers": 4},
     "stages": {"build_image": 148, "scan": 40, "terraform_plan": 23, "apply_staging": 99, "canary": 300, "promote": 14},
     "scan": {"critical": 0, "high": 0, "medium": 4},
     "slo": {"total": 2_300_000, "errors": 920, "p95_ms": 590}},
    {"id": "r-104", "version": "2026.12.1", "title": "Worker pool tuning", "build": {"rounding": "half_even", "workers": 8},
     "stages": {"build_image": 139, "scan": 37, "terraform_plan": 20, "apply_staging": 91, "canary": 300, "promote": 13},
     "scan": {"critical": 0, "high": 0, "medium": 2},
     "slo": {"total": 2_280_000, "errors": 570, "p95_ms": 560}},
    {"id": "r-105", "version": "2026.12.2", "title": "Schema-aware export", "build": {"rounding": "half_even", "workers": 8},
     "stages": {"build_image": 160, "scan": 44, "terraform_plan": 24, "apply_staging": 118, "canary": 300, "promote": 16},
     "scan": {"critical": 0, "high": 0, "medium": 5},
     "slo": {"total": 2_400_000, "errors": 3_840, "p95_ms": 720}},
    {"id": "r-106", "version": "2026.12.3", "title": "Export streaming", "build": {"rounding": "half_even", "workers": 8},
     "stages": {"build_image": 144, "scan": 39, "terraform_plan": 22, "apply_staging": 95, "canary": 300, "promote": 14},
     "scan": {"critical": 0, "high": 0, "medium": 2},
     "slo": {"total": 2_350_000, "errors": 470, "p95_ms": 600}},
]
INITIAL_LIVE = "r-102"
SLO_TARGETS = {"availability": 0.999, "window_days": 30, "p95_ms": 800}

# Run numbers whose "average" step lands exactly on a half cent.
TIE_RUNS = {3, 7, 12, 17}
TEMPLATE_TOTAL_RUNS = {2, 5, 9, 14, 16, 19}


def _has_tie(rows: list[dict]) -> bool:
    by: dict[str, dict[str, int]] = {}
    for r in rows:
        if r["amount_cents"] is not None:
            by.setdefault(r["region"], {})[r["id"]] = r["amount_cents"]
    for v in by.values():
        mean = Decimal(sum(v.values())) / Decimal(len(v))
        if mean.quantize(Decimal(1), rounding=ROUND_HALF_EVEN) != mean.quantize(Decimal(1), rounding=ROUND_HALF_UP):
            return True
    return False


def _runs() -> list[dict]:
    rng = random.Random(1215)
    runs = []
    for n in range(1, 21):
        kind = "total" if n in TEMPLATE_TOTAL_RUNS else "average"
        while True:
            rows = []
            for i in range(rng.randint(9, 14)):
                rows.append({"id": f"o{n:02d}{i:02d}", "region": rng.choice(REGIONS), "amount_cents": rng.randint(1500, 95000)})
            if rng.random() < 0.7:
                rows.append({"id": rows[0]["id"], "region": rows[0]["region"], "amount_cents": rows[0]["amount_cents"]})
            if rng.random() < 0.6:
                rows.append({"id": f"o{n:02d}x1", "region": rng.choice(REGIONS), "amount_cents": None})
            if n in TIE_RUNS and kind == "average":
                rows += [{"id": f"o{n:02d}t1", "region": "nordics", "amount_cents": 2000}, {"id": f"o{n:02d}t2", "region": "nordics", "amount_cents": 2001}]
                break
            if not _has_tie(rows):
                break
        runs.append({
            "id": f"run-{n:02d}", "tenant": TENANTS[(n - 1) % len(TENANTS)], "template": kind,
            "name": "Sales by region, cleaned and ranked" if kind == "average" else "Order totals by region, ranked",
            "rows": rows,
        })
    return runs


RUNS = _runs()
for _r in RUNS:
    if _r["template"] == "average" and int(_r["id"][-2:]) not in TIE_RUNS:
        assert not _has_tie(_r["rows"]), _r["id"]


def releases() -> list[dict]:
    return deepcopy(RELEASES)


def release(rid: str) -> dict | None:
    return next((deepcopy(r) for r in RELEASES if r["id"] == rid), None)


APPLIED_PLAN = {
    "format_version": "1.2", "terraform_version": "1.9.8",
    "resource_changes": [
        {"address": "module.runner.aws_ecs_service.engine", "type": "aws_ecs_service",
         "change": {"actions": ["update"], "before": {"task_definition": "engine:40"}, "after": {"task_definition": "engine:41"}}},
        {"address": "module.runner.aws_ecs_task_definition.engine", "type": "aws_ecs_task_definition",
         "change": {"actions": ["create"], "before": None, "after": {"family": "engine", "revision": 41}}},
    ],
}

DEPENDENCIES = {
    "module.runner.aws_ecs_service.engine": [
        "module.runner.aws_ecs_task_definition.engine", "module.runner.aws_db_instance.state",
        "module.runner.aws_efs_file_system.artifacts", "module.runner.aws_s3_bucket.exports",
    ],
    "module.runner.aws_ecs_task_definition.engine": [],
    "module.runner.aws_db_instance.state": [],
    "module.runner.aws_efs_file_system.artifacts": [],
    "module.runner.aws_efs_access_point.legacy": ["module.runner.aws_efs_file_system.artifacts"],
    "module.runner.aws_s3_bucket.exports": [],
    "module.runner.aws_s3_bucket_lifecycle_configuration.exports": ["module.runner.aws_s3_bucket.exports"],
}
