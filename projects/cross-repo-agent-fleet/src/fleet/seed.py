from __future__ import annotations

CHANGE = {
    "title": "Add lot_number to orders",
    "ask": (
        "Chemical and polymer orders must carry the supplier lot number for traceability. Add `lot_number` to the "
        "order model, store it, return it from the API, show it in the orders table, and switch the feature on in "
        "the ECS task. It must be nullable (existing rows have no lot), every query must stay tenant-scoped, and "
        "the web type must match what the SDK can really return."
    ),
}

SDK_MODELS = '''from dataclasses import asdict, dataclass, fields


@dataclass
class Order:
    id: int
    tenant_id: str
    product: str
    qty_kg: int

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Order":
        return cls(**{f.name: d[f.name] for f in fields(cls) if f.name in d})
'''

SDK_CHECK = '''import sys

sys.path.insert(0, ".")
from dataclasses import fields

from orders_sdk.models import Order

names = [f.name for f in fields(Order)]
sample = {"id": 1, "tenant_id": "t", "product": "p", "qty_kg": 5}
o = Order.from_dict(sample)
assert o.to_dict()["id"] == 1
assert set(o.to_dict()) == set(names), "to_dict keys differ from fields"
assert Order.from_dict(o.to_dict()) == o, "round trip failed"
print("sdk ok:", ",".join(names))
'''

API_MIGRATION_1 = """CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  product TEXT NOT NULL,
  qty_kg INTEGER NOT NULL
);
CREATE INDEX orders_tenant ON orders (tenant_id);
"""

API_QUERIES = '''COLUMNS = "id, tenant_id, product, qty_kg"


def list_orders(db, tenant_id):
    return db.execute(f"SELECT {COLUMNS} FROM orders WHERE tenant_id = ? ORDER BY id", (tenant_id,)).fetchall()


def get_order(db, tenant_id, order_id):
    return db.execute(f"SELECT {COLUMNS} FROM orders WHERE tenant_id = ? AND id = ?", (tenant_id, order_id)).fetchone()
'''

API_SERIALIZERS = '''def order_to_json(row):
    return {"id": row[0], "tenantId": row[1], "product": row[2], "qtyKg": row[3]}
'''

API_CHECK = '''import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, ".")
from app.queries import get_order, list_orders
from app.serializers import order_to_json

db = sqlite3.connect(":memory:")
for m in sorted(Path("migrations").glob("*.sql")):
    db.executescript(m.read_text())
db.execute("INSERT INTO orders (id, tenant_id, product, qty_kg) VALUES (1, 'a', 'PVC resin', 500)")
db.execute("INSERT INTO orders (id, tenant_id, product, qty_kg) VALUES (2, 'b', 'Nitrile latex', 200)")
assert [r[0] for r in list_orders(db, "a")] == [1]
assert get_order(db, "a", 2) is None, "tenant a read tenant b order"
assert order_to_json(list_orders(db, "a")[0])["product"] == "PVC resin"
print("api ok")
'''

WEB_TYPES = '''export interface Order {
  id: number;
  tenantId: string;
  product: string;
  qtyKg: number;
}
'''

WEB_TABLE = '''import type { Order } from "./types";

export const COLUMNS: { key: keyof Order; header: string }[] = [
  { key: "id", header: "Order" },
  { key: "product", header: "Product" },
  { key: "qtyKg", header: "Quantity (kg)" },
];

export function OrdersTable({ rows }: { rows: Order[] }) {
  return (
    <table>
      <thead><tr>{COLUMNS.map((c) => <th key={c.key}>{c.header}</th>)}</tr></thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.id}>{COLUMNS.map((c) => <td key={c.key}>{String(r[c.key] ?? "")}</td>)}</tr>
        ))}
      </tbody>
    </table>
  );
}
'''

WEB_CHECK = '''import re
from pathlib import Path

types = Path("src/types.ts").read_text()
table = Path("src/OrdersTable.tsx").read_text()
keys = set(re.findall(r"^\\s+(\\w+):", types, re.M))
cols = re.findall(r'key: "(\\w+)"', table)
assert cols, "no columns"
missing = [c for c in cols if c not in keys]
assert not missing, f"columns not in Order type: {missing}"
print("web ok:", ",".join(cols))
'''

INFRA_TF = '''resource "aws_ecs_task_definition" "orders_api" {
  family = "orders-api"
  container_definitions = jsonencode([{
    name  = "orders-api"
    image = "orders-api:latest"
    environment = [
      { name = "ORDERS_FEATURES", value = "orders.v2" }
    ]
  }])
}
'''

INFRA_CHECK = '''import re
from pathlib import Path

tf = Path("ecs.tf").read_text()
assert tf.count("{") == tf.count("}") and tf.count("[") == tf.count("]"), "unbalanced brackets"
m = re.search(r'name = "ORDERS_FEATURES", value = "([^"]*)"', tf)
assert m, "ORDERS_FEATURES missing"
print("infra ok:", m.group(1))
'''

REPOS = {
    "sdk": {
        ".gitignore": "__pycache__/\n",
        "orders_sdk/__init__.py": "",
        "orders_sdk/models.py": SDK_MODELS,
        "check.py": SDK_CHECK,
    },
    "api": {
        ".gitignore": "__pycache__/\n",
        "app/__init__.py": "",
        "app/queries.py": API_QUERIES,
        "app/serializers.py": API_SERIALIZERS,
        "migrations/001_orders.sql": API_MIGRATION_1,
        "check.py": API_CHECK,
    },
    "web": {"src/types.ts": WEB_TYPES, "src/OrdersTable.tsx": WEB_TABLE, "check.py": WEB_CHECK},
    "infra": {"ecs.tf": INFRA_TF, "check.py": INFRA_CHECK},
}
