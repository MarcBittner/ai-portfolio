"""Everything the page shows for one choice of first account, made from the exports."""

import hashlib
import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from tenantstops import files, rules
from tenantstops.count import count
from tenantstops.finder import Index, find
from tenantstops.made_up import build
from tenantstops.order import best_order, old_accounts
from tenantstops.testfirms import HELD_BACK, WORKING
from tenantstops.words import describe

START = "stafftools"
SEEDS = (*WORKING, *HELD_BACK)
RECORD = Path(__file__).parent / "checked/record.json"


@lru_cache(maxsize=1)
def exports() -> dict:
    return build().dump()


def names() -> dict:
    return {a["key"]: a["name"] for a in exports()["accounts"]}


def choices() -> list[str]:
    return old_accounts(exports())


def _day(text: str) -> str:
    d = date.fromisoformat(text)
    return f"{d:%B} {d.day}"


@lru_cache(maxsize=1)
def counted() -> dict:
    out = count(SEEDS)
    out.pop("misses")
    return out


def _count_line() -> str:
    c = counted()
    missed = f"missed {c['missed']}"
    if c["missed_quarterly"]:
        missed += f" ({c['missed_quarterly']} of them a job that runs once a quarter)"
    return (f"{c['companies']} test companies, {c['stops']} things that stop: {missed}, named for no reason "
            f"{c['named_for_nothing']}. {c['outside']} of the {c['stops']} stood in no list of the account that "
            "moves, only in another account, in GitHub or in the network log.")


def _inside(account: str) -> dict:
    ex = exports()
    ix = Index(ex)
    every = [s for a in choices() for s in find(ex, a)["stops"]]
    cost = {c["resourceId"].lower(): c["costInBillingCurrency"] for c in ex["costs"]}
    services = []
    for rid, r in ix.resources.items():
        if ix.account_of(r) != account or r["type"] in rules.PLUMBING:
            continue
        title = r["tags"]["service"]
        signs_in = sorted({s["service"] for s in every if s["target_id"] == rid and s["kind"] != "cluster"})
        needs = sorted({s["target_title"] for s in every if s["service"] == title and s["kind"] != "cluster"})
        services.append({"name": title, "owner": r["tags"]["owner"], "signs_in": signs_in, "needs": needs,
                         "cost": cost.get(rid, 0)})
    return {"services": services, "total": sum(s["cost"] for s in services)}


def _plan(result: dict, locked: bool) -> list[dict]:
    early = []
    if any(s["kind"] == "cluster" for s in result["stops"]):
        early.append("What cannot move is rebuilt beside the old one. The old one goes on running, so this can "
                     "still be undone.")
    if locked:
        early.append("Change the lock on the files, then prove that they still open.")
    reasons = "a repair below has no named person, or a fresh list from the exports differs from the approved one"
    if result["again"]["vaults"]:
        reasons += ", or nobody there may write the key vault's access entries"
    lines = [{"when": "Days before", "text": t} for t in early]
    return lines + [
        {"when": "Until 9:45 PM", "text": "Everything prepared can be thrown away at no harm."},
        {"when": "9:45 PM", "text": f"Last look, go or stop. Stop if {reasons}."},
        {"when": "10:00 PM", "text": "The move. From here only forward: Microsoft's page says you cannot go back."},
        {"when": "Then", "text": "The repairs in the order of the list, each with the check that shows it worked."},
    ]


@lru_cache(maxsize=8)
def show(first: str) -> dict:
    ex, who = exports(), names()
    order = best_order(ex, first)
    saturday = order["dates"][0]
    result = find(ex, first, saturday=saturday)
    docs = files.build(ex, result)
    stops = []
    for s in result["stops"]:
        refs = [{"file": name, "from": a, "to": b} for name, doc in docs.items() if name != "move-to-main.yml"
                for a, b in sorted(set(doc.refs.get(s["id"], [])))]
        stops.append({**describe(s, who), "files": refs, "unlisted": s["unlisted"],
                      "evidence": s.get("evidence", ""), "matters": s["matters"]})
    staying = sum(1 for s in result["stops"] if s["caller_account"] not in ("", first))
    verb = "would stop" if order["locked"] else "stop"
    if staying:
        whose = f"{staying} of them belong to accounts that are not moving."
    else:
        whose = "None of them belongs to an account that is not moving."
    headline = f"{len(stops)} things {verb} on Saturday, {_day(saturday)}. {whose}"
    refusal = ""
    if order["locked"]:
        refusal = ("Not on January 23: its files are locked with a key that moves at the same time, and they could "
                   f"be lost for good. First change the lock, then {_day(saturday)} is the first date.")
    base = best_order(ex, START)
    compare = ""
    if first != START:
        compare = (f"Before: {base['first_stops']} stop, {base['twice']} links repaired twice. Now: "
                   f"{order['first_stops']} stop, {order['twice']} repaired twice.")
    out = {
        "first": first, "name": who[first], "saturday": _day(saturday), "headline": headline, "refusal": refusal,
        "compare": compare, "twice": order["twice"],
        "order": [{"name": who[a], "date": _day(d)} for a, d in zip(order["order"], order["dates"], strict=True)],
        "stops": stops, "left_out": result["left_out"],
        "unknown": [f"{u['name']} ({u['kind']}): not known, a person must look" for u in result["unknown"]],
        "again": [f"Custom role “{n}” is deleted and made again" for n in result["again"]["custom_roles"]]
        + [f"{n}: brought over by hand" for n in result["again"]["policies"]]
        + [f"Key vault “{n}”: told its new directory, access entries written again"
           for n in result["again"]["vaults"]]
        + [f"{n}: Microsoft sign-in switched off before the move and on again after it"
           for n in result["again"]["database_signin"]],
        "plan": _plan(result, order["locked"]), "inside": _inside(first), "count": _count_line(),
        "files": [{"name": n, "text": d.text} for n, d in docs.items()],
        "approvable": not order["locked"],
    }
    out["fingerprint"] = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()
    return out


def start() -> dict:
    record = json.loads(RECORD.read_text())
    return {
        "start": START, "accounts": [{"key": k, "name": names()[k]} for k in choices()],
        "checked": {"date": record["date"], "terraform": record["terraform"], "providers": record["providers"],
                    "ansible": record["ansible"]},
        "rules": [{"text": t, "source": u} for t, u in rules.RULES.values()],
    }
