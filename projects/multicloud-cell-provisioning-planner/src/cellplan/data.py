"""Built-in fleet, change scenarios and their answer keys (finding ids that must be raised, and no others)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .model import dump

DIR = Path(__file__).parent / "scenarios"
POLICY = {"max_wave_traffic": 30, "max_minor_step": 1}


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    guided: bool
    expected: frozenset[str]

    @property
    def text(self) -> str:
        s = yaml.safe_load((DIR / f"{self.id}.yaml").read_text())
        fleet = yaml.safe_load((DIR / "fleet.yaml").read_text())
        return dump({"title": s["title"], "policy": POLICY, "cells": fleet, "changes": s["changes"], "rollout": s["rollout"]})


SCENARIOS = {s.id: s for s in [
    Scenario("release-2026-12", "December release train", "Seven cells, a staged rollout plan, five things wrong with it.", True,
             frozenset({"QUOTA_EXCEEDED:aws-usw2-a", "PROVIDER_MISMATCH:azure-weu-a", "UPGRADE_SKEW:azure-neu-a", "UNMANAGED_DRIFT:aws-use1-a",
                        "DR_PAIR_COLLISION:gcp-euw1-a,gcp-euw4-a"})),
    Scenario("ingress-all-at-once", "Ingress bump, everywhere at once", "One safe-looking component bump sent to every cell in a single wave.", True,
             frozenset({"BLAST_RADIUS:aws-use1-a,aws-use1-stg,aws-usw2-a,azure-neu-a,azure-weu-a,gcp-euw1-a,gcp-euw4-a",
                        "DR_PAIR_COLLISION:aws-use1-a,aws-usw2-a", "DR_PAIR_COLLISION:azure-neu-a,azure-weu-a",
                        "DR_PAIR_COLLISION:gcp-euw1-a,gcp-euw4-a"})),
    Scenario("capacity-nudge", "Small capacity nudge (control)", "Three small changes, sequenced and inside every limit: expect no action.", True, frozenset()),
]}
