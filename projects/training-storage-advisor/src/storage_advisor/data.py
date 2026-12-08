"""The synthetic cluster. All names, sizes and prices are fictional."""

from __future__ import annotations

import copy
from typing import Any

TIERS: dict[str, dict[str, Any]] = {
    "vast": {"label": "VAST (NFS, all-flash)", "usd_tb_month": 40.0, "read_gbps": 90.0,
             "write_gbps": 45.0, "meta_ops": 250_000, "capacity_tb": 420.0},
    "ceph": {"label": "Ceph S3 (HDD, erasure coded)", "usd_tb_month": 8.0, "read_gbps": 12.0,
             "write_gbps": 6.0, "meta_ops": 40_000, "capacity_tb": 3000.0},
    "cold": {"label": "Cold object (archive)", "usd_tb_month": 2.5, "read_gbps": 1.5,
             "write_gbps": 1.5, "meta_ops": 5_000, "capacity_tb": 5000.0},
}

POLICY = {"max_move_tb": 50.0, "max_util_pct": 90.0, "migrate_gbps": 4.0}


def _ds(id_: str, tier: str, tb: float, avg_kb: float, idle_days: float) -> dict[str, Any]:
    return {"id": id_, "placement": {tier: tb}, "avg_file_kb": avg_kb, "last_access_days": idle_days}


def _history(used_now: float, daily: float, days: int = 30) -> list[float]:
    return [round(used_now - daily * (days - 1 - i), 4) for i in range(days)]


def seed_env() -> dict[str, Any]:
    env: dict[str, Any] = {
        "name": "Cluster ORD-1 (synthetic)",
        "gpu_hour_usd": 2.2,
        "lead_time_days": 42,
        "policy": dict(POLICY),
        "tiers": copy.deepcopy(TIERS),
        "datasets": [
            _ds("web-text-v3", "ceph", 64.0, 262_144, 0),
            _ds("img-crops-224", "vast", 38.0, 48, 0),
            _ds("code-corpus-v2", "vast", 22.0, 65_536, 1),
            _ds("eval-archive-2025", "vast", 48.0, 4_096, 210),
            _ds("speech-24k", "vast", 12.0, 16_384, 3),
            _ds("tokenized-shards-v7", "vast", 95.0, 1_048_576, 0),
            _ds("raw-ingest-landing", "vast", 100.0, 1_024, 0),
        ],
        "jobs": [
            {"id": "pretrain-llm-a", "gpus": 512, "dataset": "web-text-v3", "demand_gbps": 38.0},
            {"id": "vision-ft", "gpus": 64, "dataset": "img-crops-224", "demand_gbps": 22.0},
            {"id": "code-sft", "gpus": 32, "dataset": "code-corpus-v2", "demand_gbps": 3.0},
            {"id": "asr-train", "gpus": 16, "dataset": "speech-24k", "demand_gbps": 1.2},
            {"id": "pretrain-llm-b", "gpus": 256, "dataset": "tokenized-shards-v7", "demand_gbps": 30.0},
            {"id": "ingest", "gpus": 0, "dataset": "raw-ingest-landing", "demand_gbps": 0.5},
        ],
        "checkpoints": [
            {"id": "pretrain-llm-a", "size_tb": 0.84, "interval_min": 60, "run_hours": 96,
             "tier": "ceph", "policy": None},
            {"id": "pretrain-llm-b", "size_tb": 0.4, "interval_min": 60, "run_hours": 40,
             "tier": "vast", "policy": {"keep_last": 3, "keep_every": 6, "keep_final": True}},
        ],
        "history": {},
    }
    env["history"]["vast"] = _history(318.6, 2.4)
    return env
