"""Reads the data contracts (ODCS) and the data product descriptions (ODPS). Nothing about them is typed twice."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

import yaml

ROOT = Path(__file__).parent


@dataclass(frozen=True)
class Contract:
    test: str
    name: str
    purpose: str
    unit: str
    control: str
    answer_days: int
    severity: dict[str, str]
    checks: dict[str, str]
    file: str


@dataclass(frozen=True)
class Product:
    id: str
    name: str
    owner: str
    inputs: tuple[str, ...]
    people: int
    max_age_hours: int
    roadmap_item: str
    roadmap_date: date
    days_to_spare: int
    file: str


def _custom(node: dict) -> dict:
    return {p["property"]: p["value"] for p in node.get("customProperties", [])}


def _paths(folder: str, suffix: str) -> list[Path]:
    return sorted((ROOT / folder).glob(f"*.{suffix}.yaml"), key=lambda p: int(p.name.split("-")[0]))


@cache
def contracts() -> dict[str, Contract]:
    out = {}
    for path in _paths("contracts", "odcs"):
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        table = doc["schema"][0]
        value = next(p for p in table["properties"] if p["name"] == "result_value")
        test = doc["id"].removeprefix("lab.")
        out[test] = Contract(
            test=test,
            name=doc["name"],
            purpose=doc["description"]["purpose"],
            unit=_custom(value)["unitUcum"],
            control=_custom(table)["controlCompound"],
            answer_days=next(s["value"] for s in doc["slaProperties"] if s["property"] == "responseTime"),
            severity={q["implementation"]: q["severity"] for q in table["quality"]},
            checks={q["implementation"]: q["name"] for q in table["quality"]},
            file=f"contracts/{path.name}",
        )
    return out


@cache
def products() -> dict[str, Product]:
    out = {}
    for path in _paths("products", "odps"):
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        custom = _custom(doc)
        out[doc["id"]] = Product(
            id=doc["id"],
            name=doc["name"],
            owner=doc["team"]["name"],
            inputs=tuple(p["contractId"].split(".", 1)[1] for p in doc["inputPorts"]),
            people=custom["people"],
            max_age_hours=custom["promisedMaxAgeHours"],
            roadmap_item=custom["roadmapItem"],
            roadmap_date=date.fromisoformat(custom["roadmapDate"]),
            days_to_spare=custom["daysToSpare"],
            file=f"products/{path.name}",
        )
    return out
