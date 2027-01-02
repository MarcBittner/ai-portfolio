"""Runs the finder over the test companies and counts both faults apart."""

from tenantstops.finder import find
from tenantstops.order import old_accounts
from tenantstops.testfirms import company


def count(seeds) -> dict:
    total = {"companies": 0, "stops": 0, "missed": 0, "named_for_nothing": 0, "outside": 0,
             "missed_quarterly": 0, "misses": []}
    for seed in seeds:
        truth, exports = company(seed)
        total["companies"] += 1
        for account in old_accounts(exports):
            want = {(r["caller"], r["opens"]): r for r in truth if r["account"] == account}
            got = {(s["caller_id"].lower(), s["opens"]) for s in find(exports, account)["stops"]}
            total["stops"] += len(want)
            total["outside"] += sum(1 for r in want.values() if r["outside"])
            total["named_for_nothing"] += len(got - set(want))
            for key in set(want) - got:
                total["missed"] += 1
                quarterly = bool(want[key].get("quarterly"))
                total["missed_quarterly"] += quarterly
                total["misses"].append({"seed": seed, "account": account, "opens": key[1], "quarterly": quarterly})
    return total
