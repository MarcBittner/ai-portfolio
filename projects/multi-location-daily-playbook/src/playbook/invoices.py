"""Vendor invoice check: a loose scanner, then a second pass that reads the evidence."""
from __future__ import annotations

from playbook.data import AMENDMENTS, CONTRACT, CREDITS, INVOICE_LINES, RECEIVED, TRUTH

K = lambda ln: (ln["inv"], ln["line"])  # noqa: E731


def contract_price(item: str, on) -> tuple[int, str]:
    for a in AMENDMENTS:
        if a["item"] == item and on >= a["effective"]:
            return a["cents"], a["note"]
    return CONTRACT[item], "base contract"


def scan() -> list[dict]:
    out, seen = [], {}
    for ln in INVOICE_LINES:
        if ln["cents"] > CONTRACT[ln["item"]]:
            out.append({**ln, "kind": "price", "cents_over": (ln["cents"] - CONTRACT[ln["item"]]) * ln["qty"]})
        got = RECEIVED.get(K(ln))
        if got is not None and ln["qty"] > got:
            out.append({**ln, "kind": "quantity", "cents_over": (ln["qty"] - got) * ln["cents"]})
        sig = (ln["inv"], ln["loc"], ln["item"], ln["qty"])
        if sig in seen:
            out.append({**ln, "kind": "duplicate", "cents_over": ln["qty"] * ln["cents"]})
        seen[sig] = ln["line"]
    return out


def verify(cands: list[dict]) -> list[dict]:
    res = []
    for c in cands:
        verdict, why, cents = "real", "", c["cents_over"]
        if c["kind"] == "price":
            price, note = contract_price(c["item"], c["date"])
            if c["cents"] <= price:
                verdict, why = "dropped", f"price is within the amended schedule ({note})"
            else:
                cents = (c["cents"] - price) * c["qty"]
        elif c["kind"] == "quantity":
            if any(x["inv"] == c["inv"] and x["line"] == c["line"] for x in CREDITS):
                verdict, why = "dropped", "a credit memo already covers the short delivery"
        elif c["kind"] == "duplicate" and RECEIVED.get(K(c), 0) >= c["qty"] * 2:
            verdict, why = "dropped", "two deliveries were received"
        res.append({**c, "verdict": verdict, "why": why, "cents": cents if verdict == "real" else 0})
    return res


def run(second_pass: bool = True) -> list[dict]:
    v = verify(scan())
    return [c for c in v if c["verdict"] == "real"] if second_pass else v


def key(c: dict) -> tuple[str, int]:
    return (c["inv"], c["line"])


def truth_keys() -> dict:
    return dict(TRUTH)
