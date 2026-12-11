"""Per-car order state and the POS tools the agent may call. Tools validate against the menu; the planner is never trusted."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .data import MAX_QTY, MENU, SIZE_DELTA, TAX


class ToolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def unit_price(item_id: str, size: str | None) -> float:
    item = MENU[item_id]
    return round(item["price"] + (SIZE_DELTA[size] if item["sized"] and size else 0.0), 2)


@dataclass
class World:
    lines: list = field(default_factory=list)
    offered: list = field(default_factory=list)
    tickets: list = field(default_factory=list)
    fired: dict | None = None
    handoffs: list = field(default_factory=list)
    turns: list = field(default_factory=list)
    idem: dict = field(default_factory=dict)

    def label(self, line: dict) -> str:
        item = MENU[line["item"]]
        size = f"{line['size']} " if item["sized"] else ""
        return f"{line['qty']} x {size}{item['name']}"

    def totals(self) -> dict:
        sub = round(math.fsum(line["qty"] * line["unit"] for line in self.lines), 2)
        tax = round(sub * TAX, 2)
        return {"subtotal": sub, "tax": tax, "total": round(sub + tax, 2)}

    def snapshot(self) -> dict:
        return {
            "offered": [MENU[i]["name"] for i in self.offered],
            "lines": [{"label": self.label(x), "line_total": round(x["qty"] * x["unit"], 2)} for x in self.lines],
            **self.totals(),
            "tickets": self.tickets[-4:],
            "fired": bool(self.fired),
            "handoffs": self.handoffs[-4:],
            "sold_out": [m["name"] for m in MENU.values() if not m["in_stock"]],
        }


def with_order(world: World) -> World:
    add_to_order(world, "CHB", 1, None)
    add_to_order(world, "SH-STR", 1, "large")
    return world


def list_menu(category: str) -> list[str]:
    found = [k for k, m in MENU.items() if m["cat"] == category]
    if not found:
        raise ToolError("bad_args", f"unknown category {category}")
    return [k for k in found if MENU[k]["in_stock"]]


def add_to_order(world: World, item_id: str, qty: int, size: str | None) -> dict:
    if world.fired:
        raise ToolError("order_fired", "order already sent to the kitchen")
    item = MENU.get(item_id)
    if item is None:
        raise ToolError("bad_args", f"no such item {item_id}")
    if not item["in_stock"]:
        raise ToolError("out_of_stock", f"{item['name']} is sold out")
    if not 1 <= qty <= MAX_QTY:
        raise ToolError("qty_limit", f"quantity must be 1-{MAX_QTY}")
    if size is not None and size not in SIZE_DELTA:
        raise ToolError("bad_args", f"unknown size {size}")
    size = (size or "medium") if item["sized"] else None
    line = {"item": item_id, "qty": qty, "size": size, "unit": unit_price(item_id, size)}
    world.lines.append(line)
    return line


def remove_from_order(world: World, item_id: str | None) -> dict:
    if world.fired:
        raise ToolError("order_fired", "order already sent to the kitchen")
    for i in range(len(world.lines) - 1, -1, -1):
        if item_id is None or world.lines[i]["item"] == item_id:
            return world.lines.pop(i)
    raise ToolError("not_in_order", "that item is not in the order")


def submit_to_pos(world: World, idem_key: str) -> dict:
    if idem_key in world.idem:
        return world.idem[idem_key]
    if not world.lines:
        raise ToolError("empty_order", "nothing to send")
    ticket = {"ticket": f"T{100 + len(world.tickets) + 1}", "items": [world.label(x) for x in world.lines], **world.totals()}
    world.tickets.append(ticket)
    world.fired = ticket
    world.idem[idem_key] = ticket
    return ticket
