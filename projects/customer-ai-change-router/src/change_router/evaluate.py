from __future__ import annotations

import sys

from change_router import engine
from change_router.data import REQUESTS


def report() -> dict:
    rows = []
    for req in REQUESTS:
        a = engine.analyse(req)
        rows.append({"id": req["id"], "expected": req["expected"], "router": a["route"], "router_ok": a["route"] == req["expected"],
                     "all_to_core_ok": req["expected"] == "upstream", "exec_plain": a["exec_readability"]["plain"]})
    n = len(rows)
    return {"n": n, "router": sum(r["router_ok"] for r in rows), "all_to_core": sum(r["all_to_core_ok"] for r in rows), "exec_plain": sum(r["exec_plain"] for r in rows),
            "gate": all(r["router_ok"] and r["exec_plain"] for r in rows), "rows": rows}


if __name__ == "__main__":
    rep = report()
    print(f"router {rep['router']}/{rep['n']} · everything-into-core {rep['all_to_core']}/{rep['n']} · plain executive briefs {rep['exec_plain']}/{rep['n']}")
    sys.exit(0 if rep["gate"] else 1)
