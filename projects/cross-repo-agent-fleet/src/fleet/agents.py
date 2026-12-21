from __future__ import annotations

from pathlib import Path

from fleet import seed
from fleet.gitops import write

TASKS = {
    "sdk": {"repo": "sdk", "owns": ["orders_sdk/models.py"], "goal": "add lot_number to the Order model, optional"},
    "api": {
        "repo": "api",
        "owns": ["app/queries.py", "app/serializers.py", "migrations/002_lot_number.sql"],
        "goal": "add the column, select it, return it, and add a lookup by lot",
    },
    "web": {
        "repo": "web",
        "owns": ["src/types.ts", "src/OrdersTable.tsx"],
        "goal": "type the field and show a Lot column",
    },
    "infra": {"repo": "infra", "owns": ["ecs.tf"], "goal": "turn the lot_number feature on in the ECS task"},
    "sdk-units": {
        "repo": "sdk",
        "owns": ["orders_sdk/models.py"],
        "goal": "add a unit field (kg or lb) next to the quantity",
    },
}

PLANS = {
    "disjoint": ["sdk", "api", "web", "infra"],
    "overlapping": ["sdk", "sdk-units", "api", "web", "infra"],
}


def _sdk(root: Path, state: dict) -> None:
    text = seed.SDK_MODELS.replace("    qty_kg: int\n", "    qty_kg: int\n    lot_number: str | None = None\n")
    write(root, {"orders_sdk/models.py": text})


def _sdk_units(root: Path, state: dict) -> None:
    text = seed.SDK_MODELS.replace("    qty_kg: int\n", "    qty_kg: int\n    unit: str = \"kg\"\n")
    write(root, {"orders_sdk/models.py": text})


def _api(root: Path, state: dict) -> None:
    ddl = "ALTER TABLE orders ADD COLUMN lot_number TEXT"
    if state.get("notnull"):
        ddl += " NOT NULL DEFAULT ''"
    queries = seed.API_QUERIES.replace('qty_kg"', 'qty_kg, lot_number"')
    if state.get("leak"):
        queries += (
            '\n\ndef find_by_lot(db, lot_number):\n'
            '    return db.execute(f"SELECT {COLUMNS} FROM orders WHERE lot_number = ?", (lot_number,)).fetchall()\n'
        )
    else:
        queries += (
            '\n\ndef find_by_lot(db, tenant_id, lot_number):\n'
            '    return db.execute(\n'
            '        f"SELECT {COLUMNS} FROM orders WHERE tenant_id = ? AND lot_number = ?", (tenant_id, lot_number)\n'
            '    ).fetchall()\n'
        )
    ser = seed.API_SERIALIZERS.replace('"qtyKg": row[3]}', '"qtyKg": row[3], "lotNumber": row[4]}')
    write(root, {"migrations/002_lot_number.sql": ddl + ";\n", "app/queries.py": queries, "app/serializers.py": ser})


def _web(root: Path, state: dict) -> None:
    ts = "string" if state.get("nonnull") else "string | null"
    types = seed.WEB_TYPES.replace("  qtyKg: number;\n", f"  qtyKg: number;\n  lotNumber: {ts};\n")
    table = seed.WEB_TABLE.replace(
        '  { key: "qtyKg", header: "Quantity (kg)" },\n',
        '  { key: "qtyKg", header: "Quantity (kg)" },\n  { key: "lotNumber", header: "Lot" },\n',
    )
    write(root, {"src/types.ts": types, "src/OrdersTable.tsx": table})


def _infra(root: Path, state: dict) -> None:
    write(root, {"ecs.tf": seed.INFRA_TF.replace('"orders.v2"', '"orders.v2,orders.lot_number"')})


BUILDERS = {"sdk": _sdk, "sdk-units": _sdk_units, "api": _api, "web": _web, "infra": _infra}

SEEDED = {"api": {"leak": True, "notnull": True}, "web": {"nonnull": True}}
FIXES = {"tenant-isolation": ("api", "leak"), "rollout": ("api", "notnull"), "contract": ("web", "nonnull")}


def initial_state(task: str, seed_defects: bool) -> dict:
    return dict(SEEDED.get(task, {})) if seed_defects else {}


def run_agent(task: str, root: Path, state: dict, feedback: list[dict]) -> str:
    for f in feedback:
        owner, flag = FIXES.get(f["reviewer"], (None, None))
        if owner == task and flag:
            state[flag] = False
    BUILDERS[task](root, state)
    return "reworked on " + ", ".join(sorted({f["reviewer"] for f in feedback})) if feedback else "first pass"
