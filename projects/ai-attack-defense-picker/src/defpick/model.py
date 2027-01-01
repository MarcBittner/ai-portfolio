"""Reads a quarter file and refuses one the arithmetic cannot use."""

from pathlib import Path

import yaml

DATA = Path(__file__).parent / "data"
QUARTERS = {"1": "plan.yaml", "2": "second.yaml"}


def load(quarter: str = "1") -> dict:
    data = yaml.safe_load((DATA / QUARTERS[quarter]).read_text())
    if "base" in data:
        data = _overlay(yaml.safe_load((DATA / data.pop("base")).read_text()), data)
    check(data)
    return data


def _overlay(base: dict, change: dict) -> dict:
    """A second quarter is the first one with named threats and items altered."""
    for key, value in change.items():
        if key in ("threats", "items", "today"):
            by_id = {row["id"]: row for row in base[key]}
            for row in value:
                by_id[row["id"]].update(row)
        else:
            base[key] = value
    return base


def check(data: dict) -> None:
    threats = {t["id"] for t in data["threats"]}
    items = {i["id"] for i in data["items"]}
    for row in data["today"] + data["items"]:
        for effect in row["effects"]:
            if effect["threat"] not in threats:
                raise ValueError(f"{row['id']}: unknown threat {effect['threat']}")
            result = effect.get("stops") or effect["smaller"]
            if "tested" in result:
                stopped, tries = result["tested"]
                if not 0 <= stopped <= tries or tries < 1:
                    raise ValueError(f"{row['id']}: {stopped} of {tries} is not a test result")
            elif not 0 < result["seller"] <= 100:
                raise ValueError(f"{row['id']}: a seller's figure is a share of 100")
    for row in data["items"]:
        if row.get("needs") and row["needs"] not in items:
            raise ValueError(f"{row['id']}: needs an unknown item")
