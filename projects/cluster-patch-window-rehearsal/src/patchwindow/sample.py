"""The invented site. sample.yaml is an export from a real API server (tools/real_cluster.py)."""

from functools import cache
from pathlib import Path

from .cluster import read_dump, slim

PATH = Path(__file__).with_name("sample.yaml")


@cache
def sample_objects():
    return slim(read_dump(PATH.read_text()))


def sample_request():
    return {
        "start": "01:00", "end": "04:00", "patch_min": 12, "reserve_min": 30, "timeout_min": 10,
        "order": ["cp-1", "cp-2", "cp-3", "wrk-1", "wrk-2", "wrk-3", "cmp-1", "cmp-2"],
        "agreed": {"adms/power-flow": 8, "adms/load-forecast": 30, "adms/training-simulator": 180,
                   "oms/map-tiles": 5, "monitoring/prometheus": 15},
        "default_agreed": 0,
    }
