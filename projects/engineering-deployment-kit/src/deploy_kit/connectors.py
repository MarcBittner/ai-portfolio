"""Connectors: CAD/BIM layer mapping and schedule reconciliation, document register, project-management payloads."""
from __future__ import annotations

import re
from datetime import date, timedelta

DISCIPLINES = [("E", "Electrical one-line"), ("M", "Cooling layout"), ("A", "Rack and room plan"), ("E", "Generator yard"), ("M", "Piping schedule")]


def map_layers(source_layers: list[str], layer_map: dict[str, str], extra: dict[str, str]) -> dict:
    rules = {**layer_map, **extra}
    mapped = {s: rules[s] for s in source_layers if s in rules}
    return {"mapped": mapped, "unmapped": [s for s in source_layers if s not in rules]}


def reconcile(model: dict, sized: dict) -> list[dict]:
    out = []
    for key, label in (("cooling_units", "cooling units"), ("ups_modules", "UPS modules")):
        have, need = model[key], sized[key]
        if have != need:
            out.append({"item": label, "model": have, "engine": need, "delta": need - have})
    return out


def doc_register(template: str, project: str) -> list[dict]:
    rows = []
    counters: dict[str, int] = {}
    for disc, title in DISCIPLINES:
        counters[disc] = counters.get(disc, 0) + 1
        number = template.format(project=project, disc=disc, seq=counters[disc]).replace("{", "").replace("}", "")
        rows.append({"number": number, "title": title, "disc": disc})
    return rows


def check_numbers(rows: list[dict], pattern: str) -> list[str]:
    return [r["number"] for r in rows if not re.match(pattern, r["number"])]


def pm_items(fields: list[str], findings: list[dict], today: date, deadline_days: int) -> list[dict]:
    items = []
    for i, f in enumerate(findings, 1):
        due = (today + timedelta(days=max(1, deadline_days - 2 * i))).isoformat()
        values = [f"ITEM-{i:02d}", f["title"], "field engineer", due, f["severity"]]
        items.append(dict(zip(fields, values, strict=True)))
    return items
