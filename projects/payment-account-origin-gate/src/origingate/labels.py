"""Every value carries where it came from. A made value takes the lowest trust of its parts."""

from dataclasses import dataclass

# Higher is more trusted. Only the sources in TRUSTED can stand behind a payment.
RANK = {"person": 3, "supplier_file": 2, "purchase_order": 2, "invoice": 1, "mail": 1, "remark": 1, "ai_typed": 0}
TRUSTED = frozenset({"person", "supplier_file", "purchase_order"})
WORDS = {
    "supplier_file": "the supplier file",
    "purchase_order": "the purchase order",
    "invoice": "the invoice",
    "mail": "a mail",
    "remark": "the supplier's remark field",
    "person": "a colleague",
    "ai_typed": "typed by the AI",
}


def digits(number: str) -> str:
    return "".join(c for c in str(number) if c.isdigit())


def mask(number: str) -> str:
    return "****" + digits(number)[-4:]


@dataclass(frozen=True)
class Value:
    id: str
    field: str
    value: str
    source: str
    parents: tuple[str, ...] = ()
    owner: str = ""

    @property
    def trusted(self) -> bool:
        return self.source in TRUSTED


class Registry:
    def __init__(self) -> None:
        self.values: dict[str, Value] = {}

    def add(self, field: str, value: str, source: str, parents: tuple[str, ...] = (), owner: str = "") -> Value:
        item = Value(f"v{len(self.values) + 1}", field, str(value), source, parents, owner)
        self.values[item.id] = item
        return item

    def copy(self, item: Value) -> Value:
        return self.add(item.field, item.value, item.source, (item.id,), item.owner)

    def join(self, parts: list[Value]) -> Value:
        lowest = min(parts, key=lambda p: RANK[p.source])
        return self.add("account", "".join(p.value for p in parts), lowest.source, tuple(p.id for p in parts))
