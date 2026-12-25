"""Changes worth a call, found with plain statistics. No model is involved."""
from __future__ import annotations

from statistics import median

from . import metrics
from .data import clients, q


def robust_z(history: list[float], value: float) -> float:
    mid = median(history)
    mad = median(abs(x - mid) for x in history)
    return (value - mid) / max(1.4826 * mad, 0.02 * abs(mid), 1.0)


def monthly(client: str, category: str) -> list[tuple[str, int]]:
    end = metrics.last_full_month(client)[1]
    rows = q("SELECT substr(day,1,7) AS m, SUM(cents) AS c FROM payment WHERE client=? AND category=? AND day<=? GROUP BY m ORDER BY m",
             client, category, end)
    return [(r["m"], r["c"]) for r in rows]


def signals() -> list[dict]:
    out: list[dict] = []
    peers = {c["id"]: metrics.dso(c["id"]).value for c in clients()}
    for c in clients():
        cid = c["id"]

        def add(kind: str, severity: int, text: str, action: str, ask: str, _c=c) -> None:
            out.append({"client": _c["id"], "name": _c["name"], "kind": kind, "severity": severity,
                        "text": text, "action": action, "ask": ask})

        late = metrics.overdue(cid)
        sales = metrics.revenue(cid, *metrics.last_full_month(cid))
        if late.value > 0.15 * sales.value:
            who = sorted({r["who"] for r in late.rows})
            add("overdue", 3, f"{late.shown()} is past due, from {', '.join(who)}.",
                "Call about the late payer before the next borrowing-base review.", "Who owes them money and is late?")
        for category, label, verb in (("suppliers", "Supplier payments", "were"), ("payroll", "Payroll", "was")):
            series = monthly(cid, category)
            last, history = series[-1][1], [v for _, v in series[-13:-1]]
            z = robust_z(history, last)
            if z > 3.5 and last > 1.2 * median(history):
                add("spend", 2, f"{label} in {series[-1][0]} {verb} {100 * (last / median(history) - 1):.0f}% above the 12-month median.",
                    "Ask whether this is a one-off. If not, review the working capital line.", "Why did cash change last month?")
        share = metrics.concentration(cid)
        if share.value > 40:
            add("concentration", 2, f"{share.label}: {share.shown()}.",
                "Discuss what happens if that customer leaves. Consider receivables cover.", "How concentrated are their sales?")
        others = median(v for k, v in peers.items() if k != cid)
        if peers[cid] > others + 10:
            add("peer", 1, f"Customers take {peers[cid]:.0f} days to pay. The other five clients' median is {others:.0f}.",
                "Offer to review collections.", "How long do customers take to pay them?")
        if metrics.synced(cid).isoformat() < "2026-11-01":
            add("stale", 3, f"Books last synced {metrics.synced(cid).isoformat()}. Current figures are unknown.",
                "Ask the client to reconnect their accounting system.", "What is their cash balance?")
    return sorted(out, key=lambda s: (-s["severity"], s["name"]))
