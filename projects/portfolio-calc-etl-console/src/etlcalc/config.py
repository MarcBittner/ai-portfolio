from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

PATH = Path(__file__).with_name("pipeline.yaml")
KNOWN_CHECKS = {"weights_sum_to_one", "no_weight_above_cap", "trades_net_to_zero", "holdings_reconcile", "rejects_explained"}


def load_text() -> str:
    return PATH.read_text()


def load() -> dict[str, Any]:
    return validate(yaml.safe_load(load_text()))


def validate(cfg: dict[str, Any]) -> dict[str, Any]:
    for section in ("universe", "extract", "transform", "engine", "checks"):
        if section not in cfg:
            raise ValueError(f"config missing section: {section}")
    e = cfg["engine"]
    if not 0 < e["max_weight"] <= 1:
        raise ValueError("engine.max_weight must be in (0, 1]")
    if e["max_weight"] * cfg["universe"]["securities"] < 1:
        raise ValueError("max_weight too small: the cap cannot sum to 100% across the universe")
    unknown = set(cfg["checks"]) - KNOWN_CHECKS
    if unknown:
        raise ValueError(f"unknown checks: {sorted(unknown)}")
    return cfg


def with_overrides(cfg: dict[str, Any], overrides: dict[str, dict[str, Any]]) -> dict[str, Any]:
    out = copy.deepcopy(cfg)
    for section, values in overrides.items():
        out[section].update(values)
    return validate(out)
