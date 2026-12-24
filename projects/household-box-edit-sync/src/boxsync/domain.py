"""The rules of a recurring box. State is a fold over a journal of operations, so the journal alone rebuilds it."""
import copy

FREE_FROM = 3500
FEE = 499
MAX_QTY = 20


class Misuse(ValueError):
    """The same operation id arrived with different content."""


def sample() -> dict:
    def item(name: str, price: int, stock: int, swap: str | None = None) -> dict:
        return {"name": name, "price": price, "stock": stock, "swap": swap}

    def line(qty: int, price: int, swap: bool = False) -> dict:
        return {"qty": qty, "price": price, "swap": swap}

    return {
        "box": 1,
        "catalog": {
            "detergent": item("Laundry detergent sheets", 1395, 40),
            "dish": item("Dish soap refill, lemon", 895, 25, "dish-plain"),
            "dish-plain": item("Dish soap refill, unscented", 945, 30, "dish"),
            "hand": item("Hand soap refill", 795, 60),
            "sponges": item("Cellulose sponges, 4 pack", 550, 80),
            "towels": item("Bamboo paper towels", 1295, 35),
            "glass": item("Glass cleaner concentrate", 650, 20),
        },
        "lines": {"detergent": line(1, 1395), "dish": line(1, 895, True), "hand": line(2, 795), "sponges": line(1, 550)},
        "receipts": [],
        "answers": {},
    }


def unit_price(state: dict, sku: str) -> int:
    """A price rise after the customer agreed is ours to carry in this box. A price cut is passed on."""
    return min(state["lines"][sku]["price"], state["catalog"][sku]["price"])


def shipping(goods: int) -> int:
    return 0 if goods == 0 or goods >= FREE_FROM else FEE


def quote(state: dict) -> dict:
    goods = sum(line["qty"] * unit_price(state, sku) for sku, line in state["lines"].items())
    fee = shipping(goods)
    return {"goods": goods, "fee": fee, "total": goods + fee, "to_free": max(0, FREE_FROM - goods)}


def apply(state: dict, op: dict) -> dict:
    """Changes the state and returns the answer. An id that was answered before gets that answer again."""
    known = state["answers"].get(op["op_id"])
    if known:
        if known["op"] != op:
            raise Misuse("This operation id was used for something else.")
        return known["answer"]
    if op["type"] == "edit":
        answer = _edit(state, op)
    elif op["type"] == "cutoff":
        answer = _pack(state)
    else:
        state["catalog"][op["sku"]][op["type"]] = op["value"]
        answer = {"kind": "applied"}
    state["answers"][op["op_id"]] = {"op": op, "answer": answer}
    return answer


def _edit(state: dict, op: dict) -> dict:
    sku, lines = op["sku"], state["lines"]
    if op["box"] != state["box"]:
        return {"kind": "late"}
    line = lines.get(sku)
    if op["field"] == "swap":
        if not line:
            return {"kind": "moot"}
        if line["swap"] == op["value"]:
            return {"kind": "applied"}
        if line["swap"] != op["base"]:
            return {"kind": "conflict", "theirs": line["swap"]}
        line["swap"] = op["value"]
        return {"kind": "applied"}
    now, wanted = line["qty"] if line else 0, op["value"]
    if now == wanted:
        return {"kind": "applied"}
    if now != op["base"]:
        return {"kind": "conflict", "theirs": now}
    if wanted == 0:
        del lines[sku]
        return {"kind": "applied"}
    price = state["catalog"][sku]["price"]
    if wanted > now:
        if op["price_seen"] < price:
            return {"kind": "price", "now": price}
        lines[sku] = {"qty": wanted, "price": price, "swap": bool(line and line["swap"])}
    else:
        line["qty"] = wanted
    return {"kind": "applied"}


def _pack(state: dict) -> dict:
    catalog, shown = state["catalog"], quote(state)
    out = []
    for sku, line in state["lines"].items():
        sent = min(line["qty"], catalog[sku]["stock"])
        catalog[sku]["stock"] -= sent
        out.append({"sku": sku, "ordered": line["qty"], "sent": sent, "unit": unit_price(state, sku),
                    "missing": line["qty"] - sent, "swap": None})
    for entry in out:  # after all direct orders, so that a swap never takes a unit somebody asked for by name
        other = catalog[entry["sku"]]["swap"]
        if entry["missing"] and other and state["lines"][entry["sku"]]["swap"] and catalog[other]["stock"]:
            sent = min(entry["missing"], catalog[other]["stock"])
            catalog[other]["stock"] -= sent
            entry["missing"] -= sent
            entry["swap"] = {"sku": other, "sent": sent, "unit": min(entry["unit"], catalog[other]["price"])}
    goods = sum(e["sent"] * e["unit"] + (e["swap"]["sent"] * e["swap"]["unit"] if e["swap"] else 0) for e in out)
    # The fee follows what was ordered: running out of stock must not cost the customer free shipping.
    fee = shown["fee"] if goods else 0
    receipt = {"box": state["box"], "lines": out, "goods": goods, "fee": fee, "total": goods + fee, "shown": shown["total"]}
    state["receipts"].append(receipt)
    state["box"] += 1
    for sku, line in state["lines"].items():
        line["price"] = catalog[sku]["price"]
    return {"kind": "packed", "receipt": copy.deepcopy(receipt)}


def fold(journal: list[dict]) -> dict:
    state = sample()
    for op in journal:
        apply(state, op)
    return state


def last_write_wins(journal: list[dict]) -> list[dict]:
    """The same operations under the common shortcut: every save overwrites, today's price, fee on what was sent."""
    state, results, seen = sample(), [], set()
    catalog, lines = state["catalog"], state["lines"]
    overwritten: list[dict] = []
    for op in journal:
        if op["op_id"] in seen or op.get("answers"):  # nobody was asked, so there is no answer to replay
            continue
        seen.add(op["op_id"])
        if op["type"] in ("price", "stock"):
            catalog[op["sku"]][op["type"]] = op["value"]
        elif op["type"] == "edit" and op["field"] == "qty":
            sku, now = op["sku"], lines.get(op["sku"], {"qty": 0})["qty"]
            if op["box"] != state["box"]:
                continue
            if now not in (op["base"], op["value"]):
                overwritten.append({"sku": sku, "was": now, "by": op["device"], "value": op["value"]})
            if op["value"] == 0:
                lines.pop(sku, None)
            else:
                agreed = op["price_seen"] if op["value"] > now or sku not in lines else lines[sku]["price"]
                lines[sku] = {"qty": op["value"], "price": agreed, "swap": False}
        elif op["type"] == "cutoff":
            sent = {sku: min(line["qty"], catalog[sku]["stock"]) for sku, line in lines.items()}
            goods = sum(n * catalog[sku]["price"] for sku, n in sent.items())
            results.append({
                "box": state["box"], "total": goods + shipping(goods), "overwritten": overwritten,
                "missing": [{"sku": s, "units": line["qty"] - sent[s]} for s, line in lines.items() if line["qty"] > sent[s]],
                "dearer": [{"sku": s, "agreed": line["price"], "charged": catalog[s]["price"]}
                           for s, line in lines.items() if sent[s] and catalog[s]["price"] > line["price"]],
            })
            overwritten = []
            state["box"] += 1
            for sku, n in sent.items():
                catalog[sku]["stock"] -= n
                lines[sku]["price"] = catalog[sku]["price"]
    return results
