"""The preview is a pure function of (order, quote, account). No clock, no model, no I/O,
so the audit log can recompute any past preview and compare hashes."""

import hashlib
import json

MAX_NOTIONAL = 4_000_000
COLLAR_BPS = 500
EQUITY_MARGIN_BPS = 5_000


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def digest(obj) -> str:
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def buying_power(account: dict) -> int:
    return account["cash"] * 10_000 // EQUITY_MARGIN_BPS - account["reserved"]


def build(order: dict, quote: dict, account: dict, disabled: frozenset = frozenset()) -> dict:
    """`disabled` switches a risk check off so the eval can prove it catches the regression."""
    side, qty, symbol = order["side"], order["qty"], order["symbol"]
    limit = order.get("limit_price")
    touch = quote["ask"] if side == "buy" else quote["bid"]
    marketable = limit is None or (limit >= touch if side == "buy" else limit <= touch)
    price = touch if marketable else limit
    notional = price * qty * quote["multiplier"]
    option = quote["kind"] == "option"
    # Options are paid in full; equity buys use 2:1 margin. Expressed in buying-power cents.
    cost = notional * (10_000 // EQUITY_MARGIN_BPS if option else 1) if side == "buy" else 0
    held = account["positions"].get(symbol, 0)
    power = buying_power(account)
    after = held + qty if side == "buy" else held - qty

    checks = []

    def check(rule: str, ok: bool, detail: str, cite: str):
        if rule not in disabled:
            checks.append({"rule": rule, "ok": ok, "detail": detail, "cite": cite})

    check("trading_halt", not quote["halted"],
          f"{symbol} is halted" if quote["halted"] else f"{symbol} is open for trading", "Q1")
    check("order_size", notional <= MAX_NOTIONAL,
          f"order value {money(notional)}, limit per order {money(MAX_NOTIONAL)}", "R1")
    if limit is not None:
        away = (limit - touch if side == "buy" else touch - limit) * 10_000 // touch
        check("price_collar", away <= COLLAR_BPS,
              f"limit {money(limit)} against market {money(touch)}; "
              f"more than {COLLAR_BPS // 100}% through the market is refused", "Q1")
    if side == "buy":
        check("buying_power", cost <= power,
              f"needs {money(cost)} of {money(power)} buying power"
              + (" (options are paid in full)" if option else " (2:1 margin)"), "A1")
    else:
        check("no_short_sale", qty <= held,
              f"selling {qty}, holding {held}; this account may not sell short", "A1")

    body = {
        "order": order,
        "quote": quote,
        "account": account,
        "price": price,
        "marketable": marketable,
        "notional": notional,
        "buying_power_before": power,
        "buying_power_after": power - cost if side == "buy" else power,
        "position_before": held,
        "position_after": after if marketable else held,
        "checks": checks,
        "allowed": all(c["ok"] for c in checks),
    }
    body["hash"] = digest(body)
    return body


def explain(p: dict) -> list[str]:
    """Why-sentences built from the computed preview; each cites the evidence it came from."""
    o, q = p["order"], p["quote"]
    kind = "market order" if o.get("limit_price") is None else f"limit {money(o['limit_price'])}"
    mult = f" x {q['multiplier']}" if q["multiplier"] > 1 else ""
    out = [
        f"{o['side'].title()} {o['qty']} {o['symbol']}, {kind}. "
        f"Market is {money(q['bid'])} bid, {money(q['ask'])} ask [Q1].",
        f"Estimated value {o['qty']}{mult} x {money(p['price'])} = {money(p['notional'])}.",
    ]
    failed = [c for c in p["checks"] if not c["ok"]]
    if failed:
        out += [f"Refused: {c['detail']} [{c['cite']}]." for c in failed]
    elif p["marketable"]:
        out.append(
            f"It would fill now. Position goes from {p['position_before']} to "
            f"{p['position_after']} [A1]."
        )
    else:
        out.append("The limit is away from the market, so it would rest until cancelled.")
    return out
