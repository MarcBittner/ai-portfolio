"""The five invented incidents the app opens with."""

from functools import cache
from pathlib import Path

import yaml


@cache
def _all():
    files = sorted(Path(__file__).parent.glob("*.yaml"))
    return {s["id"]: s for s in (yaml.safe_load(f.read_text()) for f in files)}


def get(sample_id):
    return _all()[sample_id]


def listing():
    return list(_all().values())
