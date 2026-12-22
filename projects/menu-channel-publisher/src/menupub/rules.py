"""What each channel should show, and whether the POS can take an order. No I/O."""
import hashlib
import json


def channel_price(base_cents: int, markup_pct: int) -> int:
    return (base_cents * (100 + markup_pct) + 50) // 100


def desired(items: list[dict], channel: dict, short_names: dict[int, str]) -> list[dict]:
    return [{"item_id": i["id"], "name": short_names.get(i["id"], i["name"]),
             "price_cents": channel_price(i["price_cents"], channel["markup_pct"]), "available": i["available"]}
            for i in items]


def fingerprint(menu: list[dict]) -> str:
    return hashlib.sha256(json.dumps(menu, sort_keys=True).encode()).hexdigest()


def too_long(menu: list[dict], limit: int) -> dict | None:
    return next((m for m in menu if len(m["name"]) > limit), None)


def backoff_seconds(attempt: int) -> float:
    return min(5 * 2 ** (attempt - 1), 30)


def check_order(lines: list[dict], items: dict[int, dict], markup_pct: int) -> tuple[str, str, int] | None:
    """Return (code, message, item_id) for the first line the POS cannot take."""
    for line in lines:
        item = items[line["item_id"]]
        if not item["available"]:
            return "SOLD_OUT", f"{item['name']} is sold out in the POS", item["id"]
        expected = channel_price(item["price_cents"], markup_pct)
        if line["paid_cents"] != expected:
            message = f"{item['name']} was sold at ${line['paid_cents'] / 100:.2f}, the POS expects ${expected / 100:.2f}"
            return "PRICE_MISMATCH", message, item["id"]
    return None
