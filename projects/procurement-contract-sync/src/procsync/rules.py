"""Checks an order against the contracts its lines draw on."""

from datetime import date
from decimal import Decimal


def money(value: Decimal) -> str:
    return f"{value:,.2f}"


def check(order, supplier_id: int | None, contracts: dict, committed: dict, today: date) -> list[dict]:
    issues = []
    if supplier_id is None:
        issues.append(("new_supplier", None,
                       f"{order.supplier_name} (tax ID {order.tax_id}) is not in the supplier list."))
    totals: dict[str, Decimal] = {}
    for line in order.lines:
        totals[line.contract_ref] = totals.get(line.contract_ref, Decimal(0)) + line.amount
    for ref, total in totals.items():
        contract = contracts.get(ref)
        if contract is None:
            issues.append(("unknown_contract", ref, f"No contract {ref} exists."))
            continue
        if supplier_id is not None and contract["supplier_id"] != supplier_id:
            issues.append(("wrong_supplier", ref, f"{ref} is a contract with a different supplier."))
        if contract["ends"] < today:
            issues.append(("expired", ref, f"{ref} ended on {contract['ends']:%d %b %Y}."))
        if contract["currency"] != order.currency:
            issues.append(("currency", ref, f"{ref} is in {contract['currency']}, the order is in {order.currency}."))
        if contract["terms_days"] != order.terms_days:
            issues.append(("terms", ref,
                           f"The order says net {order.terms_days}; {ref} says net {contract['terms_days']}."))
        over = committed.get(ref, Decimal(0)) + total - contract["ceiling"]
        if over > 0:
            limit = money(contract["ceiling"])
            issues.append(("ceiling", ref, f"This order takes {ref} {money(over)} over its limit of {limit}."))
    return [{"code": code, "contract": ref, "message": message} for code, ref, message in issues]


# What a person may do about each kind of problem. Anything not listed can only be rejected.
WAIVABLE = {"ceiling": "Approve going over the limit",
            "terms": "Post with the contract's terms"}

RUNBOOK = {
    "new_supplier": "Set up the supplier and their contract with vendor management, then resend.",
    "unknown_contract": "Ask the buyer for the correct agreement number and resend as a new revision.",
    "wrong_supplier": "The line cites another supplier's contract. Fix it at the source and resend.",
    "expired": "Renew or extend the contract, or reject the order.",
    "currency": "Raise a new order in the contract currency.",
    "terms": "The contract wins: post with its terms, and correct the supplier record at the source.",
    "ceiling": "Get the budget owner's approval, or amend the contract first.",
    "waiting_retry": "Check the ERP's status page, then press Retry. Retrying cannot create a second document.",
}
