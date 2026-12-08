"""The verified step catalogue. Each step is code; the model never runs anything."""

from dataclasses import dataclass, field

from . import data


@dataclass(frozen=True)
class Step:
    name: str
    requires: tuple[str, ...] = ()
    effect: bool = False
    risky: bool = False
    args: dict = field(default_factory=dict)
    summary: str = ""


ORDER_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["id", "customer", "currency", "lines", "notes"],
    "properties": {
        "id": {"type": "string", "pattern": r"^O-\d{4}$"},
        "customer": {"type": "string", "minLength": 1, "maxLength": 60},
        "currency": {"type": "string", "enum": ["USD"]},
        "notes": {"type": "string", "maxLength": 500},
        "ledger_drift_cents": {"type": "integer"},
        "drift_permanent": {"type": "boolean"},
        "lines": {
            "type": "array",
            "minItems": 1,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["sku", "qty", "unit_cents"],
                "properties": {
                    "sku": {"type": "string"},
                    "qty": {"type": "integer", "minimum": 1, "maximum": 1000},
                    "unit_cents": {"type": "integer", "minimum": 1},
                },
            },
        },
    },
}

_ORDER_ID = {"order_id": {"type": "string", "pattern": r"^O-\d{4}$"}}
_MONEY = {"type": "integer", "minimum": 1, "maximum": 100_000_000}


def _args(**props) -> dict:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(props),
        "properties": props,
    }


STEPS: tuple[Step, ...] = (
    Step("load_order", args=_args(**_ORDER_ID), summary="Read the order from the ERP"),
    Step(
        "validate_order",
        ("load_order",),
        args=_args(**_ORDER_ID),
        summary="Enforce the order schema",
    ),
    Step(
        "compute_tax",
        ("validate_order",),
        args=_args(**_ORDER_ID),
        summary="Subtotal plus 8.25% tax",
    ),
    Step(
        "check_credit", ("validate_order",), args=_args(**_ORDER_ID), summary="Customer credit line"
    ),
    Step(
        "reserve_stock", ("validate_order",), args=_args(**_ORDER_ID), summary="Reserve inventory"
    ),
    Step(
        "create_invoice",
        ("compute_tax", "check_credit", "reserve_stock"),
        args=_args(**_ORDER_ID),
        summary="Create the invoice record",
    ),
    Step(
        "post_to_ledger",
        ("create_invoice",),
        effect=True,
        risky=True,
        args=_args(
            order_id=_ORDER_ID["order_id"],
            amount_cents=_MONEY,
            idem_key={"type": "string", "minLength": 8},
        ),
        summary="Post the invoice to the ledger (side effect)",
    ),
    Step(
        "verify_ledger",
        ("post_to_ledger",),
        args=_args(**_ORDER_ID),
        summary="Read the ledger back and compare",
    ),
    Step(
        "repair_ledger",
        effect=True,
        args=_args(
            order_id=_ORDER_ID["order_id"],
            amount_cents=_MONEY,
            idem_key={"type": "string", "minLength": 8},
        ),
        summary="Post a correcting entry (side effect)",
    ),
    Step(
        "notify_customer",
        ("verify_ledger",),
        effect=True,
        args=_args(
            order_id=_ORDER_ID["order_id"],
            invoice_id={"type": "string", "pattern": r"^INV-O-\d{4}$"},
            message={
                "type": "string",
                "minLength": 10,
                "maxLength": 240,
                "pattern": r"^(?!.*(https?://|www\.)).+$",
            },
        ),
        summary="Send the confirmation (side effect, model drafts the text)",
    ),
    Step("finish", ("notify_customer",), args=_args(**_ORDER_ID), summary="Seal the run"),
)
BY_NAME = {s.name: s for s in STEPS}
MAX_REPAIRS = 2
APPROVAL_LIMIT_CENTS = 1_000_000


def order_totals(order: dict) -> tuple[int, int, int]:
    subtotal = sum(line["qty"] * line["unit_cents"] for line in order["lines"])
    tax = (subtotal * data.TAX_BPS + 5000) // 10000
    return subtotal, tax, subtotal + tax


def ledger_sum(effects: list[dict]) -> int:
    return sum(e["recorded_cents"] for e in effects if e["kind"].startswith("ledger"))
