"""Built-in scenarios and their answer keys (finding ids that must be raised, and no others)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

DIR = Path(__file__).parent / "scenarios"


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    guided: bool
    brief: str
    text: str
    expected: frozenset[str]


_KEY = {
    "agent-platform": {"IMAGE_TAG_UNPINNED", "NO_RESOURCE_LIMITS", "OVER_BUDGET"},
    "storefront-api": {"IMAGE_TAG_UNPINNED", "NO_RESOURCE_LIMITS", "OVER_BUDGET"},
    "batch-worker": set(),
    "risky-service": {"IMAGE_TAG_UNPINNED", "NO_RESOURCE_LIMITS", "SINGLE_REPLICA_SLO", "RUNS_AS_ROOT", "PLAINTEXT_SECRET", "NO_HEALTH_PATH", "SLO_UNREACHABLE"},
    "single-cloud-four-nines": {"SLO_UNREACHABLE"},
    "authz-decision-api": {"NO_RESOURCE_LIMITS", "PLAINTEXT_SECRET"},
}


def _load() -> dict[str, Scenario]:
    out = {}
    for sid, key in _KEY.items():
        raw = yaml.safe_load((DIR / f"{sid}.yaml").read_text())
        out[sid] = Scenario(sid, raw["title"], raw["blurb"], raw["guided"], raw.get("brief", ""), yaml.safe_dump(raw["spec"], sort_keys=False), frozenset(key))
    return out


SCENARIOS = _load()
