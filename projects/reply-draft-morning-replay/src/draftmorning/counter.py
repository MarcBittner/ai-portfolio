"""A second count of the right answer, from the order and the page, to compare with the hand-written one.

Written before the check. The check must not import it: it reads what the customer wants, which the check never sees.
"""

from datetime import date

TODAY = date(2027, 1, 5)


def _rules(pages, shop, topic, bought):
    for p in pages["pages"]:
        if (p["shop"], p["topic"]) == (shop, topic) and p["from"] <= bought and (not p["until"] or bought <= p["until"]):
            return p["rules"]
    raise LookupError((shop, topic, bought))


def _days(since, until=TODAY):
    return ((until if isinstance(until, date) else date.fromisoformat(until)) - date.fromisoformat(since)).days


def _one(shop, order, want, pages):
    kind = want["want"]
    items = [i for i in order["items"] if not want.get("items") or i["name"] in want["items"]]
    total = sum(i["price"] for i in items)
    age = _days(order["bought"])

    def rules(topic):
        return _rules(pages, shop, topic, order["bought"])

    if kind == "where":
        return "info", 0
    if kind == "return":
        r = rules("returns")
        blocked = age > r["days"] or any(i["sale"] or i["cat"] == "knife" for i in items)
        return ("refuse", 0) if blocked else ("refund", total - r["label_fee"])
    if kind == "late":
        r = rules("late")
        late = _days(order["promised"], order["delivered"])
        return ("ship_refund", order["shipping"]) if late > r["late_days"] else ("refuse", 0)
    if kind == "damaged":
        r = rules("damaged")
        if _days(order["delivered"]) > r["report_days"]:
            return "refuse", 0
        if not want.get("picture"):
            return "ask_picture", 0
        return ("refund", total + order["shipping"]) if want.get("choice") == "money" else ("replace", 0)
    if kind == "swap":
        r = rules("exchanges")
        blocked = age > r["days"] or any(i["sale"] for i in items)
        return ("refuse", 0) if blocked else ("exchange", 0)
    if kind == "fault":
        r = rules("warranty")
        return ("repair", 0) if age <= r["days"][items[0]["cat"]] else ("refuse", 0)
    raise ValueError(kind)


def right_answers(message, pages):
    orders = {o["ref"]: o for o in message["orders"]}
    out = []
    for want in message["wants"]:
        action, amount = _one(message["shop"], orders[want["order"]], want, pages)
        out.append({"order": want["order"], "action": action, "amount": float(amount)})
    return out
