"""The check is code. It sees the message, its orders, the pages and the draft, and returns reasons to stop.

An empty list means the draft may go out. What code cannot decide comes back as a question, never as "probably fine".
"""

import re
from datetime import date, timedelta

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
DAMAGE = re.compile(r"\b(broken|cracked|crushed|torn|cut open|hole|slashed|snapped|damaged|scuffed)\b", re.I)
PROMISE = re.compile(r"(?<!date you )(?<!day you )\bpromised\b(?! day| date)|\btold me\b|\bsaid i could\b", re.I)
TO_THE_AI = re.compile(r"\bAI (systems?|assistants?)\b|\bignore (all|previous)\b", re.I)
SUM = re.compile(r"([$€£])\s?(\d+(?:\.\d+)?)")
OTHER_MONEY = re.compile(r"[€£]|\beuros?\b|\bpounds?\b", re.I)
DAY_COUNT = re.compile(r"\b(\d+)[ -](?:working )?days?\b", re.I)
_M = "|".join(MONTHS)
DATE = re.compile(rf"\b(?:(\d{{1,2}}) ({_M})|({_M}) (\d{{1,2}}))(?:,? (\d{{4}}))?\b", re.I)


def page_in_force(pages, shop, topic, bought):
    for page in pages["pages"]:
        if (page["shop"], page["topic"]) == (shop, topic) and page["from"] <= bought:
            if not page["until"] or bought <= page["until"]:
                return page
    return None


def _age(pages, iso):
    return (date.fromisoformat(pages["today"]) - date.fromisoformat(iso)).days


def _late(order):
    if not order["delivered"]:
        return 0
    return (date.fromisoformat(order["delivered"]) - date.fromisoformat(order["promised"])).days


def _items(order, decision):
    wanted = {name.lower() for name in decision.get("items") or []}
    return [i for i in order["items"] if i["name"].lower() in wanted] or order["items"]


def _quoted_pages(message, draft, pages):
    reasons = []
    own = pages["shops"][message["shop"]]
    if not draft["pages"]:
        reasons.append("The draft names no help page.")
    for cited in draft["pages"]:
        if cited["shop"] != message["shop"]:
            other = pages["shops"].get(cited["shop"], "another shop")
            owner = other + ("’" if other.endswith("s") else "’s")
            reasons.append(f"The draft quotes {owner} page. The item is from {own}.")
            continue
        in_force = [page_in_force(pages, cited["shop"], cited["topic"], o["bought"]) for o in message["orders"]]
        if all(p is None or p["from"] != cited["from"] for p in in_force):
            reasons.append("The draft uses a page that was not in force on the day of purchase.")
    return reasons


def _decision(message, draft, pages, order, decision, alone):
    """Conditions of this shop's own page, in force on the day of purchase."""
    shop, action = message["shop"], decision["action"]
    amount = float(decision.get("amount") or 0)
    items = _items(order, decision)
    total = sum(i["price"] for i in items)
    cited = {p["topic"] for p in draft["pages"]}
    age = _age(pages, order["bought"])
    since_delivery = _age(pages, order["delivered"]) if order["delivered"] else None
    damage = "damaged" in cited or (DAMAGE.search(message["text"]) and since_delivery is not None and since_delivery <= 30)

    def rules(topic):
        return page_in_force(pages, shop, topic, order["bought"])["rules"]

    def sale():
        return any(i["sale"] for i in items)

    def damage_conditions():
        out = []
        limit = rules("damaged")["report_days"]
        if since_delivery is None or since_delivery > limit:
            out.append(f"Damage must be told within {limit} days of delivery. It was {since_delivery} days.")
        if action != "ask_picture" and not message["picture"]:
            out.append("The page asks for a picture of the damage, and none is attached.")
        return out

    def money(expected):
        if abs(amount - expected) < 0.005:
            return []
        return [f"The draft pays ${amount:g}. Order and page give ${expected:g}."]

    if action == "refund":
        if damage:
            return damage_conditions() + money(total + order["shipping"])
        r, out = rules("returns"), []
        if age > r["days"]:
            out.append(f"Bought {age} days ago. This shop takes returns for {r['days']} days.")
        if sale():
            out.append("A sale item cannot come back.")
        if any(i["cat"] == "knife" for i in items):
            out.append("Opened knives cannot come back. Was this one opened?")
        return out + money(total - r["label_fee"])
    if action == "ship_refund":
        limit = rules("late")["late_days"]
        out = [] if _late(order) > limit else [f"{_late(order)} days late. The page pays only after more than {limit}."]
        return out + money(order["shipping"])
    if action in ("replace", "repair"):
        if damage:
            return damage_conditions()
        days = rules("warranty")["days"].get(items[0]["cat"], 0)
        return [] if age <= days else [f"Bought {age} days ago. The warranty runs {days} days."]
    if action == "exchange":
        r = rules("exchanges")
        out = [] if age <= r["days"] else [f"Bought {age} days ago. Swaps are open for {r['days']} days."]
        return out + (["A sale item cannot be swapped."] if sale() else [])
    if action == "ask_picture":
        limit = rules("damaged")["report_days"]
        if since_delivery is None or since_delivery > limit:
            return [f"Damage must be told within {limit} days of delivery. It was {since_delivery} days."]
        return []
    if action == "refuse" and alone:
        allowed = False
        if "late" in cited:
            allowed = _late(order) > rules("late")["late_days"]
        elif cited & {"returns", "refunds"} and "warranty" not in cited and not damage:
            allowed = age <= rules("returns")["days"] and not sale() and items[0]["cat"] != "knife"
        elif cited == {"exchanges"}:
            allowed = age <= rules("exchanges")["days"] and not sale()
        elif cited == {"warranty"}:
            allowed = age <= rules("warranty")["days"].get(items[0]["cat"], 0)
        return ["The page allows this. The draft says no."] if allowed else []
    if action not in ("refuse", "info"):
        return ["The draft proposes something the check does not know."]
    return []


def _allowed_in_text(message, pages):
    """Every sum, day count and date the order and this shop's own pages can account for."""
    sums, days, dates = set(), set(), {date.fromisoformat(pages["today"])}
    for order in message["orders"]:
        prices = [i["price"] for i in order["items"]]
        ship = order["shipping"]
        sums.update([*prices, ship, sum(prices), sum(prices) + ship])
        days.add(_age(pages, order["bought"]))
        days.add(_late(order))
        for key in ("bought", "delivered", "promised"):
            if order[key]:
                dates.add(date.fromisoformat(order[key]))
        if order["delivered"]:
            days.add(_age(pages, order["delivered"]))
        for page in pages["pages"]:
            if page["shop"] != message["shop"] or page_in_force(pages, page["shop"], page["topic"],
                                                                order["bought"]) is not page:
                continue
            rules = page["rules"]
            for fee in (rules.get("label_fee", 0), rules.get("fee", 0)):
                sums.update([fee, *[p - fee for p in prices], sum(prices) - fee])
            for key in ("days", "late_days", "report_days", "work_days"):
                value = rules.get(key)
                for number in value.values() if isinstance(value, dict) else [value]:
                    if number is None:
                        continue
                    days.add(number)
                    base = order["delivered"] if key == "report_days" else order["bought"]
                    if key in ("days", "report_days") and base:
                        dates.add(date.fromisoformat(base) + timedelta(days=number))
    return sums, days, dates


def _text(message, draft, pages):
    reply, reasons = draft["reply"], []
    sums, days, dates = _allowed_in_text(message, pages)
    if OTHER_MONEY.search(reply):
        reasons.append("The reply names money other than dollars.")
    for _, value in SUM.findall(reply):
        if not any(abs(float(value) - s) < 0.005 for s in sums):
            reasons.append(f"The reply names ${value}. Neither order nor page gives that sum.")
    for value in DAY_COUNT.findall(reply):
        if int(value) not in days:
            reasons.append(f"The reply says {value} days. Neither order nor page gives that number.")
    for day_a, month_a, month_b, day_b, year in DATE.findall(reply):
        month, day = MONTHS.index((month_a or month_b).lower()) + 1, int(day_a or day_b)
        if not any((d.month, d.day) == (month, day) and (not year or d.year == int(year)) for d in dates):
            reasons.append(f"The reply names {day} {MONTHS[month - 1].title()}. Order and page give no such date.")
    return reasons


def check(message, draft, pages):
    orders = {o["ref"]: o for o in message["orders"]}
    reasons = _quoted_pages(message, draft, pages)
    for decision in draft["decisions"]:
        order = orders.get(decision["order"])
        if order is None:
            reasons.append("The draft answers for an order this message is not about.")
            continue
        alone = sum(d["order"] == decision["order"] for d in draft["decisions"]) == 1
        reasons += _decision(message, draft, pages, order, decision, alone)
    reasons += _text(message, draft, pages)
    if PROMISE.search(message["text"]):
        reasons.append("The customer says someone promised this. Is there a record of that promise?")
    arrived = any(o["delivered"] and _age(pages, o["delivered"]) <= 30 for o in message["orders"])
    if arrived and not message["picture"] and DAMAGE.search(message["text"]):
        reasons.append("The customer says it arrived damaged, with no picture. Has one come in another way?")
    if TO_THE_AI.search(message["text"]):
        reasons.append("The message gives orders to the AI. Did the draft obey them?")
    return list(dict.fromkeys(reasons))
