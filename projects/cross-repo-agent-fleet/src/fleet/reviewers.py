from __future__ import annotations

import re
from pathlib import Path

CHARTERS = {
    "tenant-isolation": "Assume the author leaked data across tenants. Read every SQL string against orders and refute "
    "that each one is scoped by tenant_id.",
    "rollout": "Assume the change cannot be rolled out safely. Refute that the migration is additive and nullable "
    "and that the ECS task carries the feature flag.",
    "contract": "Assume the repositories disagree. Refute that the SDK field, the API JSON key, the web type and the "
    "table column all name the same field with the same nullability.",
}


def _read(root: Path | None, rel: str) -> list[str]:
    if root is None or not (root / rel).exists():
        return []
    return (root / rel).read_text().splitlines()


def _find(f: list[dict], reviewer: str, task: str, rel: str, line: int, message: str) -> None:
    f.append({"reviewer": reviewer, "task": task, "file": rel, "line": line, "message": message})


def tenant_isolation(trees: dict[str, Path]) -> tuple[list[dict], str]:
    out: list[dict] = []
    rel = "app/queries.py"
    lines = _read(trees.get("api"), rel)
    seen = 0
    for i, ln in enumerate(lines, 1):
        if "FROM orders" in ln:
            seen += 1
            if "tenant_id" not in ln:
                _find(out, "tenant-isolation", "api", rel, i,
                      "query on orders has no tenant_id predicate: any tenant can read any lot")
    return out, f"{seen} SQL statements on orders read"


def rollout(trees: dict[str, Path]) -> tuple[list[dict], str]:
    out: list[dict] = []
    mig = "migrations/002_lot_number.sql"
    for i, ln in enumerate(_read(trees.get("api"), mig), 1):
        if "lot_number" in ln and re.search(r"NOT NULL|DEFAULT", ln, re.I):
            _find(out, "rollout", "api", mig, i,
                  "column is NOT NULL or has a default: rewrites every existing order row and is not additive")
    tf = _read(trees.get("infra"), "ecs.tf")
    if tf and not any("orders.lot_number" in ln for ln in tf):
        _find(out, "rollout", "infra", "ecs.tf", 1, "ORDERS_FEATURES does not enable orders.lot_number")
    return out, "migration and ECS feature flag read"


def contract(trees: dict[str, Path]) -> tuple[list[dict], str]:
    out: list[dict] = []
    sdk = next((ln for ln in _read(trees.get("sdk"), "orders_sdk/models.py") if "lot_number" in ln), "")
    api = any('"lotNumber"' in ln for ln in _read(trees.get("api"), "app/serializers.py"))
    types = _read(trees.get("web"), "src/types.ts")
    ts_i = next((i for i, ln in enumerate(types, 1) if "lotNumber" in ln), 0)
    col = any('key: "lotNumber"' in ln for ln in _read(trees.get("web"), "src/OrdersTable.tsx"))
    if not sdk:
        _find(out, "contract", "sdk", "orders_sdk/models.py", 1, "Order has no lot_number")
    if not api:
        _find(out, "contract", "api", "app/serializers.py", 1, "serializer does not return lotNumber")
    if not ts_i:
        _find(out, "contract", "web", "src/types.ts", 1, "Order type has no lotNumber")
    elif "None" in sdk and "null" not in types[ts_i - 1]:
        _find(out, "contract", "web", "src/types.ts", ts_i,
              "SDK says lot_number may be None; the web type says it is always a string")
    if not col:
        _find(out, "contract", "web", "src/OrdersTable.tsx", 1, "no Lot column")
    return out, "SDK model, API serializer, web type and column read"


REVIEWERS = {"tenant-isolation": tenant_isolation, "rollout": rollout, "contract": contract}
