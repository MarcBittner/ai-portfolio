"""Shared tool registry. Every agent calls tools from here; `writes` tools wait for a person."""

from collections.abc import Callable
from dataclasses import dataclass

from . import data

DRUG = "heparin"


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    run: Callable[[str, dict], dict]
    writes: bool = False
    needs: tuple[str, ...] = ()


def find_cabinet_variances(hospital: str, _: dict) -> dict:
    rows = data.CABINET[hospital]
    worst = max(rows, key=lambda r: r["removed"] - r["documented"])
    return {"user": worst["user"], "unit": worst["unit"], "drug": worst["drug"], "removed": worst["removed"],
            "documented": worst["documented"], "undocumented": worst["removed"] - worst["documented"]}


def compare_with_peers(hospital: str, seen: dict) -> dict:
    user = seen["find_cabinet_variances"]["user"]
    row = next(r for r in data.CABINET[hospital] if r["user"] == user)
    return {"user": user, "removed": row["removed"], "peer_average": row["peer_removed"],
            "times_peers": round(row["removed"] / row["peer_removed"], 1)}


def check_waste_witness(_: str, seen: dict) -> dict:
    user = seen["find_cabinet_variances"]["user"]
    return {"user": user, **data.WASTE[user]}


def read_shortage_notice(_: str, __: dict) -> dict:
    notice = data.SHORTAGES[DRUG]
    return {k: notice[k] for k in ("drug", "status", "resupply_days")}


def get_stock_on_hand(hospital: str, _: dict) -> dict:
    stock = data.STOCK[hospital][DRUG]
    return {**stock, "days_of_supply": round(stock["on_hand"] / stock["daily_use"], 1)}


def list_alternatives(_: str, __: dict) -> dict:
    return {"alternatives": data.SHORTAGES[DRUG]["alternatives"]}


def read_invoices(hospital: str, _: dict) -> dict:
    return {"lines": [{k: r[k] for k in ("drug", "units", "paid")} for r in data.INVOICES[hospital]]}


def check_contract_price(hospital: str, _: dict) -> dict:
    over = [
        {"drug": r["drug"], "paid": r["paid"], "contract": r["contract"],
         "overpaid": round((r["paid"] - r["contract"]) * r["units"], 2)}
        for r in data.INVOICES[hospital] if r["paid"] > r["contract"]
    ]
    return {"over_contract": over, "total_overpaid": round(sum(o["overpaid"] for o in over), 2)}


def _filed(kind: str) -> Callable[[str, dict], dict]:
    return lambda hospital, _: {"filed": kind, "hospital": data.HOSPITALS[hospital]["name"]}


REGISTRY = {
    t.name: t
    for t in (
        Tool("find_cabinet_variances", "Cabinet removals with no matching record", find_cabinet_variances),
        Tool("compare_with_peers", "Compare one user with others on the unit", compare_with_peers,
             needs=("find_cabinet_variances",)),
        Tool("check_waste_witness", "Wasted doses with no second signature", check_waste_witness,
             needs=("find_cabinet_variances",)),
        Tool("read_shortage_notice", "Current supply notice for the drug", read_shortage_notice),
        Tool("get_stock_on_hand", "Stock on the shelf and days of supply", get_stock_on_hand),
        Tool("list_alternatives", "Substitutes a pharmacist can consider", list_alternatives,
             needs=("read_shortage_notice",)),
        Tool("read_invoices", "Recent purchase lines", read_invoices),
        Tool("check_contract_price", "Price paid against contract price", check_contract_price,
             needs=("read_invoices",)),
        Tool("open_review_case", "Open a case for a pharmacist to review", _filed("review case"), writes=True),
        Tool("create_shortage_task", "Create a task for the buyer", _filed("buyer task"), writes=True),
        Tool("file_price_dispute", "File a price dispute with the wholesaler", _filed("price dispute"), writes=True),
    )
}
