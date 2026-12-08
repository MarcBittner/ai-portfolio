"""Six in-process MCP servers over one synthetic world."""

import re

from .data import ALIASES, AS_OF
from .mcp import McpServer, Tool, ToolError

STOP = {"the", "a", "of", "x", "please", "and", "for", "to"}
S = {"type": "string", "minLength": 1, "maxLength": 200}
KEY = {"type": "string", "minLength": 8, "maxLength": 80}


def tokens(text: str) -> set[str]:
    out = set()
    for t in re.findall(r"[a-z0-9.]+", text.lower()):
        t = t.strip(".")
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        if t and t not in STOP:
            out.add(t)
    return out


def score(query: str, sku: str, p: dict) -> float:
    q = tokens(query)
    have = tokens(p["name"]) | tokens(" ".join(ALIASES.get(sku, [])))
    return round(len(q & have) / len(q), 3) if q else 0.0


def build(world: dict, idem: bool = True) -> dict[str, McpServer]:
    done: dict[str, dict] = {}

    def once(args: dict, make):
        key = args["idempotency_key"]
        if idem and key in done:
            return {**done[key], "deduped": True}
        done[key] = make()
        return done[key]

    def product(sku):
        p = world["products"].get(sku)
        if not p:
            raise ToolError(f"unknown sku {sku}")
        return p

    def search(a):
        scored = sorted(
            ((score(a["query"], k, p), k) for k, p in world["products"].items()), reverse=True
        )
        return {
            "candidates": [
                {"sku": k, "name": world["products"][k]["name"], "score": s}
                for s, k in scored[:3]
                if s > 0.3
            ]
        }

    def create_order(a):
        def make():
            cust = world["customers"].get(a["customer_id"])
            if not cust:
                raise ToolError("unknown customer")
            total = 0.0
            for ln in a["lines"]:
                p = product(ln["sku"])
                if ln["qty"] > p["stock"]:
                    raise ToolError(f"{ln['sku']}: only {p['stock']} in stock")
                p["stock"] -= ln["qty"]
                total += ln["qty"] * p["price"]
            cust["balance"] = round(cust["balance"] + total, 2)
            oid = f"SO-{1000 + len(world['orders']) + 1}"
            world["orders"].append(
                {
                    "id": oid,
                    "customer_id": a["customer_id"],
                    "lines": a["lines"],
                    "total": round(total, 2),
                }
            )
            return {"order_id": oid, "total": round(total, 2)}

        return once(a, make)

    def send(a):
        def make():
            world["sent"].append({"message_id": a["message_id"], "body": a["body"]})
            return {"sent": True, "n": len(world["sent"])}

        return once(a, make)

    def book(a):
        def make():
            world["bookings"].append({"order": a["order_id"], "date": a["date"]})
            return {"booked": True, "date": a["date"]}

        return once(a, make)

    def note(a):
        def make():
            world["notes"].append({"customer": a["customer_id"], "text": a["text"]})
            return {"logged": True}

        return once(a, make)

    def find(a):
        for cid, c in world["customers"].items():
            if a.get("email") == c["email"] or a.get("licence") == c["licence"]:
                return {
                    "customer": {
                        "id": cid,
                        "name": c["name"],
                        "licence": c["licence"],
                        "kind": c["kind"],
                        "email": c["email"],
                    }
                }
        return {"customer": None}

    def licence(a):
        for c in world["customers"].values():
            if c["licence"] == a["licence"]:
                if c["status"] != "active":
                    return {"valid": False, "reason": f"licence {c['licence']} is {c['status']}"}
                if c["expires"] < AS_OF:
                    return {
                        "valid": False,
                        "reason": f"licence {c['licence']} expired {c['expires']}",
                    }
                return {"valid": True, "expires": c["expires"]}
        return {"valid": False, "reason": "licence not on file"}

    def batch(a):
        p = product(a["sku"])
        return {
            "sku": a["sku"],
            "released": p["coa"],
            "reason": "" if p["coa"] else "lab test (COA) failed, batch withheld",
        }

    def message(a):
        m = world["mail"].get(a["id"])
        if not m:
            raise ToolError("no such message")
        return {"id": a["id"], **m}

    def sheet(a):
        s = world["sheets"].get(a["id"])
        if not s:
            raise ToolError("no such sheet")
        return {"id": a["id"], **s}

    def stock(a):
        p = product(a["sku"])
        return {"sku": a["sku"], "stock": p["stock"], "price": p["price"], "name": p["name"]}

    def account(a):
        c = world["customers"].get(a["customer_id"])
        if not c:
            raise ToolError("unknown customer")
        return {"limit": c["limit"], "balance": c["balance"]}

    lines = {
        "type": "array",
        "minItems": 1,
        "items": {
            "type": "object",
            "additionalProperties": False,
            "required": ["sku", "qty"],
            "properties": {"sku": S, "qty": {"type": "integer", "minimum": 1, "maximum": 5000}},
        },
    }
    return {
        s.name: s
        for s in [
            McpServer(
                "erp",
                [
                    Tool(
                        "search_products",
                        "Fuzzy-match free text to catalogue products",
                        _obj({"query": S}),
                        search,
                    ),
                    Tool("get_stock", "Stock and price for a SKU", _obj({"sku": S}), stock),
                    Tool(
                        "get_account",
                        "Credit limit and open balance",
                        _obj({"customer_id": S}),
                        account,
                    ),
                    Tool(
                        "create_sales_order",
                        "Create a sales order and reserve stock",
                        _obj({"customer_id": S, "lines": lines, "idempotency_key": KEY}),
                        create_order,
                        write=True,
                    ),
                ],
            ),
            McpServer(
                "crm",
                [
                    Tool(
                        "find_customer",
                        "Find a customer by email or licence number",
                        _obj({"email": S, "licence": S}, required=[]),
                        find,
                    ),
                    Tool(
                        "log_note",
                        "Add a note to the account",
                        _obj(
                            {
                                "customer_id": S,
                                "text": {"type": "string", "maxLength": 500},
                                "idempotency_key": KEY,
                            }
                        ),
                        note,
                        write=True,
                    ),
                ],
            ),
            McpServer(
                "compliance",
                [
                    Tool(
                        "check_licence",
                        "Is the buyer's licence active and unexpired",
                        _obj({"licence": S}),
                        licence,
                    ),
                    Tool(
                        "check_batch",
                        "Is the SKU's current batch released (lab test passed)",
                        _obj({"sku": S}),
                        batch,
                    ),
                ],
            ),
            McpServer(
                "mail",
                [
                    Tool("get_message", "Read an inbound message", _obj({"id": S}), message),
                    Tool(
                        "send_reply",
                        "Send a reply to the buyer",
                        _obj(
                            {
                                "message_id": S,
                                "body": {"type": "string", "minLength": 1, "maxLength": 1500},
                                "idempotency_key": KEY,
                            }
                        ),
                        send,
                        write=True,
                    ),
                ],
            ),
            McpServer(
                "sheets", [Tool("read_range", "Read a spreadsheet's rows", _obj({"id": S}), sheet)]
            ),
            McpServer(
                "calendar",
                [
                    Tool(
                        "book_delivery",
                        "Book a delivery slot",
                        _obj(
                            {
                                "order_id": S,
                                "date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
                                "idempotency_key": KEY,
                            }
                        ),
                        book,
                        write=True,
                    )
                ],
            ),
        ]
    }


def _obj(props: dict, required: list[str] | None = None) -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": props,
        "required": list(props) if required is None else required,
    }
