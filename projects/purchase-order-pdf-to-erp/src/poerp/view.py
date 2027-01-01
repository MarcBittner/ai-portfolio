"""What the page shows: the sentence, the lines with their places on the PDF, and the ERP order."""

from decimal import Decimal

from .data import CUSTOMERS, MAILS
from .rules import cents


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _short(reason: str) -> str:
    first = reason[0] if reason[1:2].isupper() or reason[1:2] == "-" else reason[0].lower()
    return (first + reason[1:]).rstrip(".")


def sentence(record: dict, erp_down: bool) -> str:
    result = record["result"]
    if result["held"]:
        return result["held"]
    lines = result["lines"]
    by = {s: [x for x in lines if x["status"] == s] for s in ("clean", "held", "asked", "rejected")}
    clean, held = len(by["clean"]), len(by["held"])
    parts = []
    if record["pending"] and erp_down:
        parts.append(f"The ERP takes no orders right now. {_count(clean, 'line waits', 'lines wait')} to go there")
    elif record["erp_number"]:
        parts.append(f"{_count(clean, 'line is', 'lines are')} in the ERP as order {record['erp_number']}")
    else:
        parts.append("No line has gone to the ERP")
    if held:
        reason = _short(by["held"][0]["holds"][0]["reason"])
        more = f" (and {held - 1} more below)" if held > 1 else ""
        parts.append(f"{held} {'waits' if held == 1 else 'wait'} for you: {reason}{more}")
    if by["asked"]:
        parts.append(f"{len(by['asked'])} {'waits' if len(by['asked']) == 1 else 'wait'} for the customer")
    if by["rejected"]:
        parts.append(f"{len(by['rejected'])} rejected")
    if not held and not by["asked"] and not (record["pending"] and erp_down):
        parts.append("nothing waits for you")
    text = ", ".join(parts)
    return text + "."


def order_view(record: dict, erp_order: dict | None, erp_down: bool) -> dict:
    doc, result = record["doc"], record["result"]
    decided = {x["n"]: x for x in result["lines"]}
    lines = []
    for n, read in enumerate(doc["lines"], start=1):
        line = decided.get(n)
        entry = {"n": n, "cells": {k: read.get(k) for k in ("item", "qty", "unit", "price", "amount")},
                 "status": line["status"] if line else "whole"}
        if line:
            entry.update({k: line[k] for k in ("description", "holds", "actions", "send_qty", "send_price")})
            if line["status"] == "asked":
                why = "; ".join(_short(h["reason"]) for h in line["holds"]) or "we need to confirm it"
                entry["draft"] = (f"About your order {doc['po']['text']}, line {n}, item {line['item']}: {why}. "
                                  "Please tell us how to go on.")
        lines.append(entry)
    erp = None
    if erp_order:
        total = sum(Decimal(x["price"]) * x["qty"] for x in erp_order["lines"])
        erp = {"number": erp_order["number"], "revision": erp_order["revision"], "total": cents(total),
               "lines": erp_order["lines"]}
    po = doc["po"]["text"] if doc["po"] else ""
    return {
        "key": record["key"], "mail": record["mail"], "label": MAILS[record["mail"]][0], "po": po,
        "pages": doc["pages"], "source": doc["source"], "read_by": doc["read_by"], "revision": doc["revision"],
        "fields": {"customer": doc["customer"] and {**doc["customer"], "text": CUSTOMERS[doc["customer"]["code"]]},
                   "po": doc["po"], "date": doc["date"], "total": doc["total"]},
        "held": result["held"], "lines": lines, "sentence": sentence(record, erp_down), "erp": erp,
        "changes": record["changes"],
        "revision_mail": "m4" if po == "QL-0913" and doc["revision"] == 1 else None,
        "v": record["file_hash"][:8],
    }
