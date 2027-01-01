"""Code decides what goes to the ERP. Each doubt holds its line with the rule that held it."""

from decimal import ROUND_HALF_UP, Decimal

from .data import CATALOG, XREF, agreed_box_price
from .reader import number

RULE_NAMES = {"unread": "Not readable", "item": "Item number", "unit": "Unit of measure",
              "price": "Price agreement", "arithmetic": "Line sum", "stock": "Stock"}


def cents(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"


def _plain(value: str) -> str:
    return value.replace(",", "")


def boxes(pieces: int, pack: int) -> str:
    whole, rest = divmod(max(pieces, 0), pack)
    return f"{whole} boxes" + (f" and {rest} pieces" if rest else "")


def _order_hold(doc: dict) -> str | None:
    if doc["problem"] == "no_text":
        return "No text in this file, a person types it."
    if doc["problem"] == "layout":
        tried = " A model's reading could not be used." if doc.get("model_failed") else ""
        return "The rules do not know this layout, so a person types it." + tried
    missing = [name for key, name in (("customer", "a customer we know"), ("po", "a PO number"),
                                      ("date", "an order date"), ("total", "an order total"))
               if not doc[key] or not doc[key]["sure"]]
    if missing:
        return f"The order has no clear {', no clear '.join(missing)}, so nothing is sent."
    amounts = [number(line["amount"]["text"]) if line["amount"] else _extended(line) for line in doc["lines"]]
    if all(a is not None for a in amounts) and sum(amounts) != number(doc["total"]["text"]):
        return (f"The lines read add up to {cents(sum(amounts))}, but the total printed on the order is "
                f"{doc['total']['text']}. A line may be missing or misread, so the whole order waits.")
    return None


def _extended(line: dict) -> Decimal | None:
    qty = number(line["qty"]["text"]) if line["qty"] else None
    price = number(line["price"]["text"]) if line["price"] else None
    return None if qty is None or price is None else qty * price


def _line(n: int, read: dict, customer: str, day: str, free: dict, action: str | None) -> dict:
    text = {k: (read[k]["text"] if read[k] else "") for k in ("item", "unit", "qty", "price")}
    out = {"n": n, "item": text["item"], "unit": text["unit"].upper(), "qty": text["qty"], "price": text["price"],
           "sku": None, "description": "", "holds": [], "actions": [], "agreed_price": None,
           "send_qty": None, "send_price": None, "qty_ea": 0, "decision": action}

    def hold(rule: str, reason: str) -> None:
        out["holds"].append({"rule": rule, "name": RULE_NAMES[rule], "reason": reason})

    qty, price = number(text["qty"]), number(text["price"])
    unclear = [k for k in ("item", "unit", "qty", "price") if not read[k] or not read[k]["sure"]]
    if unclear or qty is None or price is None or qty != qty.to_integral_value() or qty <= 0:
        names = {"item": "item number", "unit": "unit", "qty": "quantity", "price": "price"}
        what = ", ".join(names[k] for k in unclear) or "quantity"
        hold("unread", f"The {what} is not clear on the page.")
    sku = XREF.get(customer, {}).get(text["item"], text["item"])
    if sku not in CATALOG:
        if text["item"]:
            hold("item", f"{text['item']} is not in our catalog or in this customer's own item numbers.")
    else:
        out["sku"] = sku
        out["description"], pack, _ = CATALOG[sku]
    if not out["holds"]:
        per_unit = {"BX": pack, "EA": 1}.get(out["unit"])
        if per_unit is None:
            hold("unit", f"Unit {out['unit']} is not box (BX) or piece (EA).")
        elif int(qty) * per_unit % pack:
            hold("unit", f"{int(qty)} pieces is not a whole number of boxes of {pack}.")
    if not out["holds"]:
        agreed = agreed_box_price(customer, sku, day)
        if agreed is None:
            hold("price", f"The agreement has no price for {sku} on {day}.")
        else:
            expected = (agreed[0] * per_unit / pack).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            out["agreed_price"] = cents(expected)
            if price != expected and action != "agreed_price":
                hold("price", f"Price {text['price']} on the order, {cents(expected)} in the agreement "
                              f"on {day}.")
        amount = number(read["amount"]["text"]) if read["amount"] else None
        if amount is not None and amount != qty * price and action != "agreed_price":
            hold("arithmetic", f"{text['qty']} times {text['price']} is {cents(qty * price)}, "
                               f"but the order prints {read['amount']['text']}.")
        send_qty = int(qty)
        available = free.get(sku, 0)
        if action == "ship_stock":
            send_qty = max(available // per_unit // (pack // per_unit or 1), 0) * (pack // per_unit or 1)
        if send_qty * per_unit > available or (action == "ship_stock" and send_qty == 0):
            hold("stock", f"{int(qty)} {'boxes' if out['unit'] == 'BX' else 'pieces'} asked, "
                          f"{boxes(available, pack)} free after reservations.")
        out["send_qty"], out["qty_ea"] = send_qty, send_qty * per_unit
        out["send_price"] = out["agreed_price"] if action == "agreed_price" else (
            _plain(cents(price)) if price is not None else None)
    out["status"] = {"ask": "asked", "reject": "rejected"}.get(action, "held" if out["holds"] else "clean")
    if out["status"] == "clean":
        free[out["sku"]] -= out["qty_ea"]
    elif out["status"] == "held":
        _offer(out, free, int(qty) if qty is not None else 0)
    return out


def _offer(out: dict, free: dict, qty: int) -> None:
    """The one button that can settle this kind of hold, then ask and reject."""
    rules = {h["rule"] for h in out["holds"]}
    if "price" in rules and out["agreed_price"]:
        out["actions"].append({
            "action": "agreed_price", "label": "Take the agreed price",
            "effect": f"The line goes to the ERP at {out['agreed_price']} instead of {out['price']}."})
    if rules == {"stock"}:
        pack = CATALOG[out["sku"]][1]
        step = 1 if out["unit"] == "BX" else pack
        there = free.get(out["sku"], 0) // pack * step
        if there:
            word = "boxes" if out["unit"] == "BX" else "pieces"
            out["actions"].append({
                "action": "ship_stock", "label": "Send what is in stock",
                "effect": f"{there} {word} go to the ERP, {qty - there} are left off the order."})
    out["actions"].append({"action": "ask", "label": "Ask the customer",
                           "effect": "The line stays out of the ERP until they answer. Nothing is mailed."})
    out["actions"].append({"action": "reject", "label": "Reject the line",
                           "effect": "The line is dropped. The rest of the order stands."})


def evaluate(doc: dict, stock: dict, decisions: dict) -> dict:
    """`stock` is the number of free pieces per item; `decisions` maps line number to action."""
    held = _order_hold(doc)
    result = {"held": held, "lines": [], "printed_total": _plain(doc["total"]["text"]) if doc["total"] else None}
    free = dict(stock)
    day = doc["date"]["iso"] if doc["date"] else ""
    customer = doc["customer"]["code"] if doc["customer"] else ""
    if not held:
        result["lines"] = [_line(n, read, customer, day, free, decisions.get(n))
                           for n, read in enumerate(doc["lines"], start=1)]
    return result
