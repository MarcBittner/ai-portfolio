"""One manager's session: accepted decisions, then what they earned once the day is known."""
from __future__ import annotations

import hashlib
import json

from playbook import invoices, plan
from playbook.data import LOCATIONS, TOMORROW, WAGE_CENTS, actual_covers
from playbook.forecast import predict


class DeskError(Exception):
    def __init__(self, status: int, reason: str):
        self.status, self.reason = status, reason


def decisions() -> list[dict]:
    out = []
    for loc, L in LOCATIONS.items():
        f = predict(loc, TOMORROW)
        st = plan.staffing(loc, f["covers"])
        if st["action"] != "hold":
            out.append({"id": f"staff-{loc}", "loc": loc, "kind": "staffing", "text":
                        f"{L['name']}: {st['action']} {st['hours']:g} labor hours tomorrow "
                        f"({st['scheduled_hours']:g} scheduled, {st['needed_hours']:g} needed for {f['covers']} covers)",
                        "cents": st["cents"], "action": st["action"], "hours": st["hours"]})
        for o in plan.orders(loc, f["covers"]):
            if o["cases"] and o["item"] == "chicken":
                out.append({"id": f"order-{loc}-chicken", "loc": loc, "kind": "order", "text":
                            f"{L['name']}: order {o['cases']} cases ({o['qty']} {o['unit']}) of {o['label']}",
                            "cents": 0, "qty": o["qty"], "item": "chicken"})
    for c in invoices.run():
        out.append({"id": f"claim-{c['inv']}-{c['line']}", "loc": c["loc"], "kind": "claim", "text":
                    f"{LOCATIONS[c['loc']]['name']}: dispute {c['inv']} line {c['line']} ({c['kind']})",
                    "cents": c["cents"]})
    return out


def realize(d: dict) -> dict:
    cov = actual_covers(d["loc"], TOMORROW)
    if d["kind"] == "staffing":
        need = cov / LOCATIONS[d["loc"]]["cplh"]
        sched = LOCATIONS[d["loc"]]["scheduled"]
        after = sched - d["hours"]
        if d["action"] == "cut":
            if after >= need:
                return {"cents": d["cents"], "note": f"saved {d['hours']:g} hours; {need:.1f} were needed, {after:g} worked"}
            short = need - after
            return {"cents": round((sched - after) * WAGE_CENTS - short * WAGE_CENTS * 3),
                    "note": f"cut too deep: {short:.1f} hours short at {cov} actual covers, valued at 3x wage"}
        helped = min(d["hours"], max(0.0, need - sched))
        return {"cents": round(helped * WAGE_CENTS * 3 - d["hours"] * WAGE_CENTS),
                "note": f"added {d['hours']:g} hours; {helped:.1f} of them covered real demand ({need:.1f} needed vs {sched:g} scheduled)"}
    if d["kind"] == "order":
        use = cov * 0.21 * 1.0
        on = LOCATIONS[d["loc"]]["on_hand"]["chicken"]
        short = max(0, use - on - d["qty"])
        return {"cents": -round(short * 185), "note": f"{use:.0f} lb used, covered" if not short else f"short by {short:.0f} lb"}
    return {"cents": d["cents"], "note": "credit requested from the vendor"}


class Desk:
    def __init__(self):
        self.decisions = {d["id"]: d for d in decisions()}
        self.taken: dict[str, str] = {}
        self.revealed = False
        self.audit: list[dict] = []

    def log(self, action: str, detail: str):
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        e = {"n": len(self.audit) + 1, "action": action, "detail": detail}
        e["hash"] = hashlib.sha256((prev + json.dumps(e, sort_keys=True)).encode()).hexdigest()
        self.audit.append(e)

    def verify_chain(self) -> bool:
        prev = "0" * 64
        for e in self.audit:
            body = {k: e[k] for k in ("n", "action", "detail")}
            if hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest() != e["hash"]:
                return False
            prev = e["hash"]
        return True

    def decide(self, did: str, verdict: str):
        if did not in self.decisions:
            raise DeskError(404, "unknown decision")
        if verdict not in ("accept", "decline"):
            raise DeskError(422, "verdict must be accept or decline")
        if self.revealed:
            raise DeskError(409, "the day is already closed; decisions are locked")
        self.taken[did] = verdict
        self.log(verdict, did)

    def close_day(self) -> dict:
        self.revealed = True
        self.log("close_day", str(TOMORROW))
        rows, total = [], 0
        for did, d in self.decisions.items():
            v = self.taken.get(did, "none")
            r = realize(d) if v == "accept" else {"cents": 0, "note": "not taken" if v == "none" else "declined"}
            if v == "accept":
                total += r["cents"]
            rows.append({"id": did, "text": d["text"], "verdict": v, "cents": r["cents"], "note": r["note"]})
        return {"date": str(TOMORROW), "rows": rows, "total_cents": total}
