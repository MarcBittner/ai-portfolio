"""An agent is a declaration: a goal, the tools it may call, and a summary built from their results."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Agent:
    key: str
    name: str
    product: str
    goal: str
    reads: tuple[str, ...]
    write: str
    summary: Callable[[dict], str]


def _diversion(seen: dict) -> str:
    v, p, w = (seen[k] for k in ("find_cabinet_variances", "compare_with_peers", "check_waste_witness"))
    return (f"{v['user']} on {v['unit']} removed {v['removed']} doses of {v['drug']}; {v['undocumented']} have no "
            f"record. That is {p['times_peers']} times the unit average of {p['peer_average']}, and "
            f"{w['unwitnessed']} of {w['wastes']} wastes had no witness. A pharmacist should review; "
            "this is a pattern, not a finding about a person.")


def _shortage(seen: dict) -> str:
    n, s, a = (seen[k] for k in ("read_shortage_notice", "get_stock_on_hand", "list_alternatives"))
    gap = s["days_of_supply"] < n["resupply_days"]
    verdict = "Stock runs out before resupply." if gap else "Stock lasts until resupply."
    return (f"{n['drug']} is on {n['status']}. {s['on_hand']} on hand at {s['daily_use']} a day is "
            f"{s['days_of_supply']} days of supply against resupply in {n['resupply_days']} days. {verdict} "
            f"Alternatives for pharmacist approval: {', '.join(a['alternatives'])}.")


def _purchasing(seen: dict) -> str:
    c = seen["check_contract_price"]
    lines = "; ".join(f"{o['drug']} paid {o['paid']:.2f}, contract {o['contract']:.2f}" for o in c["over_contract"])
    return f"{len(c['over_contract'])} purchase lines are over contract, ${c['total_overpaid']:,.2f} in total: {lines}."


AGENTS = {
    a.key: a
    for a in (
        Agent("diversion", "Diversion review", "Diversion surveillance",
              "Find the riskiest controlled-substance pattern and prepare it for pharmacist review.",
              ("find_cabinet_variances", "compare_with_peers", "check_waste_witness"), "open_review_case",
              _diversion),
        Agent("shortage", "Shortage response", "Drug shortages",
              "Work out whether stock lasts until resupply and what could replace the drug.",
              ("read_shortage_notice", "get_stock_on_hand", "list_alternatives"), "create_shortage_task", _shortage),
        Agent("purchasing", "Contract price check", "Purchasing",
              "Find purchases billed above the contract price.",
              ("read_invoices", "check_contract_price"), "file_price_dispute", _purchasing),
    )
}
