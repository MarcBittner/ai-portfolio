"""What happens with change 4: the run for each of the three choices, Saturday's order and the way back."""

import json
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache

from . import week
from .changes import RELEASE
from .check import analyse, expected, own_test, same_stock, stock
from .messages import PICKING
from .system import book, configure

CHOICES = {"go": (1, 2, 3, 4, 5, 6), "out": (1, 2, 3, 5), "units": (1, 2, 3, 4, 5, 6)}
IN_ORDER = ("sender", "empty", "release", "restart")
WORDS = ("none", "one", "two", "three", "four", "five", "six")
UNIT_WORDS = {"gal": "gallons", "L": "litres", "lb": "pounds", "kg": "kilograms", "ea": "pieces", "box": "boxes"}
PITR = "https://learn.microsoft.com/en-us/dynamics365/fin-ops-core/dev-itpro/database/database-point-in-time-restore"

STEPS = {
    "sender": "Change the shop floor system to send the unit with every line. This can be done today: "
    "the field is optional and the old version already reads it.",
    "empty": "Wait until the waiting line is empty, so every message written without a unit is booked "
    "under today's rules.",
    "release": "Put the release in. Nothing is booked while the system is down; new messages wait, each with its unit.",
    "restart": "Start booking again and look at the first oil message.",
}


def number(value):
    """A Decimal as a person writes it: at most two decimals, whole when it is ten or more."""
    step = Decimal(1) if abs(value) >= 10 else Decimal("0.01")
    text = f"{value.quantize(step, rounding=ROUND_HALF_UP):f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def with_units(messages):
    """The same messages after the shop floor system sends the unit it counts in with every line."""
    out = []
    for m in messages:
        if m["type"] == PICKING:
            lines = [
                {**line, "BOMUnitSymbol": line.get("BOMUnitSymbol") or week.ITEMS[line["ItemNumber"]]["list_unit"]}
                for line in m["content"]["PickingListLines"]
            ]
            m = {**m, "content": {**m["content"], "PickingListLines": lines}}
        out.append(m)
    return out


def saturday(order, numbers=CHOICES["units"]):
    """Plays the steps in the given order over the waiting messages and counts those booked wrongly."""
    today = configure([], week.ITEMS)
    release = [c for c in RELEASE if c["no"] in numbers]
    said = [s for c in release for s in c["statements"]]
    config, sender_sends_units, queue, booked = today, False, week.waiting(), []

    def empty():
        for message in queue:
            booked.append((config, message))
        queue.clear()

    for step in order:
        if step == "sender":
            sender_sends_units = True
        elif step == "empty":
            empty()
        elif step == "release":
            config = configure(release, week.ITEMS)
        elif step == "restart":
            # Anything written after the sender changed carries its unit; these were written before.
            empty()

    wrong = []
    for used, message in booked:
        if used is today:
            continue
        want = expected(book(today, message), message, said, week.ITEMS)
        if not same_stock(stock(book(used, message)), want):
            wrong.append(message["id"])
    return {"waiting": len(booked), "wrong_waiting": len(wrong), "units_sent": sender_sends_units}


def way_back(change, wrong):
    if any(rule[0] == "list_unit" for rule in change["rules"]):
        return {
            "kind": "data",
            "text": "It changes stored units. Take it back only before the first message is booked under it. "
            "After that, repair forward with the list of wrong bookings.",
            "note": "Going back to a saved copy of the live database loses what was booked since, "
            "and can take hours.",
            "source": PITR,
            "wrong_list": wrong,
        }
    if change["switch"]:
        return {"kind": "switch", "text": "It has its own switch: turn it off."}
    return {"kind": "package", "text": "Only program code: put back the earlier package (the program as before)."}


def _sent(line):
    unit = line.get("BOMUnitSymbol")
    return f"{line['ConsumptionBOMQuantity']:f}", UNIT_WORDS[unit] if unit else None


def opened(message, today, after, json_text):
    """One message in plain amounts: what was sent, what is booked today, what would be booked."""
    line = message["content"]["PickingListLines"][0]
    item = week.ITEMS[line["ItemNumber"]]
    quantity, unit = _sent(line)
    was, will = today.entries[0], after.entries[0]
    used = f"{number(was.list_qty)} {UNIT_WORDS[was.list_unit]}"
    booked_as = f"{number(will.list_qty)} {UNIT_WORDS[will.list_unit]}"
    unit_word = UNIT_WORDS[item["stock_unit"]]
    left = abs(was.qty) - abs(will.qty)
    gone = (
        f"{number(left)} {unit_word} of {item['group']} that are gone still stand in stock"
        if left > 0
        else f"{number(-left)} {unit_word} of {item['group']} that are still there are missing from stock"
    )
    return {
        "id": message["id"],
        "sent": f"Order {message['content']['ProductionOrderNumber']}: {item['name']}, quantity {quantity}, "
        + (f"unit {unit}" if unit else "no unit"),
        "today": f"{number(abs(was.qty))} {unit_word} taken out of stock",
        "after": f"{number(abs(will.qty))} {unit_word} taken out of stock",
        "sentence": f"{used} used; booked as {booked_as}; {gone}.",
        "json": json_text(message),
    }


def _json(value, depth=0):
    """JSON text with each Decimal written as the number it is."""
    pad = "  " * (depth + 1)
    if isinstance(value, dict):
        rows = [f"{pad}{json.dumps(k)}: {_json(v, depth + 1)}" for k, v in value.items()]
        return "{\n" + ",\n".join(rows) + "\n" + "  " * depth + "}"
    if isinstance(value, list):
        rows = [pad + _json(v, depth + 1) for v in value]
        return "[\n" + ",\n".join(rows) + "\n" + "  " * depth + "]"
    if isinstance(value, Decimal):
        return f"{value:f}"
    return json.dumps(value)


def message_json(message):
    return _json({"messageType": message["type"], "content": message["content"]})


def _listed(numbers):
    names = [str(n) for n in numbers]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _line(change, status, result, held):
    no = change["no"]
    if status == "held":
        wrong = result["wrong"][no]
        return f"Holds. Wrong stock in {wrong} messages. No message failed."
    if status == "with":
        return f"Goes only with change {_listed(held)}."
    if status == "out":
        why = [n for n in change["needs"] if n in held]
        return f"Stays out: it needs change {_listed(why)}." if why else "Stays out of this release."
    if status == "hand":
        test = change["hand_test"]
        return f"No message last week touched it; tested by hand by {test['by']} on {test['day']}."
    if status == "needs-hand":
        return "No message last week touched it. It needs a test by hand by a named person."
    if result["wanted"][no]:
        return f"May go. Stock differs in {result['wanted'][no]} messages, as the change says it will."
    return f"May go. {result['touched'][no]} messages went through it; stock is the same."


@lru_cache(maxsize=len(CHOICES))
def run(choice):
    numbers = CHOICES[choice]
    release = [c for c in RELEASE if c["no"] in numbers]
    messages, waiting = week.week(), week.waiting()
    if choice == "units":
        messages = with_units(messages)
    result = analyse(release, week.ITEMS, messages)
    if choice == "units":
        waiting_wrong = saturday(IN_ORDER, numbers)["wrong_waiting"]
    else:
        waiting_wrong = len(analyse(release, week.ITEMS, waiting)["unexplained"])

    held = [no for no, status in result["status"].items() if status == "held"]
    rows = []
    for change in RELEASE:
        no = change["no"]
        status = result["status"].get(no, "out")
        if status not in ("out", "held") and set(change["needs"]) & set(held):
            status = "with"
        row = {
            "no": no,
            "title": change["title"],
            "plain": change["plain"],
            "owner": change["owner"],
            "team": change["team"],
            "needs": change["needs"],
            "own_test": own_test(change, RELEASE, week.ITEMS),
            "status": status,
            "line": _line(change, status, result, held if status != "out" else [4]),
            "way_back": None,
        }
        if no in numbers:
            wrong_ids = [messages[i]["id"] for i, found in result["causes"].items() if no in found]
            row["way_back"] = way_back(change, wrong_ids)
            row["wrong_messages"] = result["wrong"][no]
            row["wanted_messages"] = result["wanted"][no]
            if wrong_ids:
                i = next(i for i, found in result["causes"].items() if no in found)
                row["opened"] = opened(messages[i], result["today"][i], result["after"][i], message_json)
        rows.append(row)

    verdict, also = _verdict(release, result, held, waiting_wrong, len(messages), len(waiting))
    return {
        "choice": choice,
        "included": list(numbers),
        "may_go": not held,
        "verdict": verdict,
        "also": also,
        "changes": rows,
        "messages": len(messages),
        "unexplained": len(result["unexplained"]),
        "refused": result["refused"],
        "differences_without_statements": result["differs"],
        "waiting": {"total": len(waiting), "wrong": waiting_wrong},
        "order": [STEPS[s] for s in IN_ORDER] if choice == "units" else [],
    }


def _verdict(release, result, held, waiting_wrong, total, waiting_total):
    if held:
        change = next(c for c in release if c["no"] == held[0])
        groups = sorted(
            {
                week.ITEMS[entry.item]["group"]
                for i, found in result["causes"].items()
                if change["no"] in found
                for entry in result["after"][i].entries
                if entry not in result["today"][i].entries
            }
        )
        failed = "no message fails" if not result["refused"] else f"{result['refused']} messages are refused"
        verdict = (
            f"Hold. Change {change['no']} books the wrong amount of {' and '.join(groups)} in "
            f"{result['wrong'][change['no']]} of {total} messages, and {failed}. "
            f"Owner: {change['owner']}, {change['team']}."
        )
        also = f"{waiting_wrong} of the {waiting_total} messages that wait on Saturday night would be wrong too."
        return verdict, also
    by_hand = [
        f"Change {c['no']} was not touched by last week; {c['hand_test']['by']} tested it by hand."
        for c in release
        if result["status"][c["no"]] == "hand"
    ]
    if len(release) == len(RELEASE):
        head = "All six may go, in the order below. Change the shop floor system first."
    else:
        out = [c["no"] for c in RELEASE if c not in release]
        why = " ".join(
            f"Change {c['no']} needs change {_listed(c['needs'])}."
            for c in RELEASE
            if c not in release and c["needs"]
        )
        head = f"May go with {WORDS[len(release)]} of six. Changes {_listed(out)} stay out. {why}"
    return head.strip(), " ".join(by_hand)


def release_summary():
    return {
        "changes": [
            {"no": c["no"], "title": c["title"], "plain": c["plain"], "owner": c["owner"], "team": c["team"],
             "own_test": own_test(c, RELEASE, week.ITEMS)}
            for c in RELEASE
        ],
        "messages": len(week.week()),
        "waiting": len(week.waiting()),
    }


