import threading
import uuid

from .cart import price

DECLINES = {"4000000000000002": "card declined", "4000000000009995": "insufficient funds"}
_lock = threading.Lock()
_orders: dict[str, dict] = {}
_MAX = 500


def charge(card: str, cents: int) -> tuple[bool, str]:
    digits = "".join(c for c in card if c.isdigit())
    if len(digits) != 16:
        return False, "card number must be 16 digits"
    if digits in DECLINES:
        return False, DECLINES[digits]
    return True, "approved"


def checkout(operator: str, lines: list[dict], promo: str, card: str, key: str) -> dict:
    with _lock:
        if key in _orders:
            return {**_orders[key], "replayed": True}
    quote = price(lines, promo)
    if not quote["lines"]:
        return {"ok": False, "error": "cart is empty"}
    ok, reason = charge(card, quote["total_cents"])
    if not ok:
        return {"ok": False, "error": reason}
    order = {"ok": True, "order_id": "SO-" + uuid.uuid4().hex[:8].upper(), "operator": operator,
             "charged_cents": quote["total_cents"], "card_last4": card[-4:], "replayed": False}
    with _lock:
        if len(_orders) >= _MAX:
            _orders.pop(next(iter(_orders)))
        existing = _orders.setdefault(key, order)
    return {**existing, "replayed": existing is not order}
