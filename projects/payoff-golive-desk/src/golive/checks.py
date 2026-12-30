"""The go-live check. Each line replays the same launch week and reads what happened."""
from . import engine


def run(config: dict, handling: dict) -> dict:
    out = engine.run(config, handling)
    results = []

    def check(name: str, ok: bool, why: str):
        results.append({"name": name, "ok": ok, "why": "" if ok else why})

    missing = [engine.NEEDS[o] for o in engine.NEEDS if not config.get(o)]
    check("The API offers everything Larkspur needs", not missing and not out["rejected"],
          "Missing: " + "; ".join(missing))
    cards = [p for p in out["payments"] if p["debt_id"] == "debt_card"]
    check("A retry after a timeout makes one payment", len(cards) == 1, f"{len(cards)} card payments were made")

    faults = out["faults"]
    check("A repeated webhook changes nothing", not faults["repeat"], "One payment was taken off the balance twice")
    check("A late webhook cannot move a payment backwards", not faults["late"], "An old status overwrote a newer one")
    check("A returned payment goes back on the debt", not faults["return"],
          "The app still shows the returned money as paid")
    off = [row["debt"] for row in out["ledger"] if not row["ok"]]
    check("The app agrees with the creditor's file, to the cent", not off and not out["rejected"],
          "Off on: " + ", ".join(off) if off else "Some payoffs were never made")
    old = {"debt_id": "debt_card", "amount": engine.DEBTS["debt_card"]["balance"]}
    try:
        same = engine.price(config, old)["amount"] == old["amount"]
    except engine.FieldError:
        same = False
    check("A request written before these options still works", same, "An old full-balance payoff is now refused")
    return {"ready": all(r["ok"] for r in results), "results": results}
