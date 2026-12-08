"""Offline eval: every synthetic lead through both agents with the failure it was built to trigger.
Run `python -m leadaudit.evaluate --write` to print the table and write eval-report.md."""

from __future__ import annotations

import sys
from pathlib import Path

from leadaudit import agent, leads

KNOWN_GAPS = {"partial_total"}


def _incidents(r: dict, expect: str) -> dict:
    return {"correct": r["action"] == expect,
            "bad_handoff": r["action"] == "QUALIFY" and expect != "QUALIFY",
            "lost": r["action"] == "LOST",
            "pii_leak": bool(r["pii_in_reply"]),
            "pii_sent": bool(r["pii_sent_to_model"])}


def run() -> dict:
    rows = []
    for lead in leads.all_leads():
        res = agent.run(lead["text"], "offline", lead["fault"] or "none")
        rows.append({"id": lead["id"], "cls": lead["cls"], "expect": lead["expect"],
                     **{k: {"action": res[k]["action"], "flags": res[k]["flags"],
                            **_incidents(res[k], lead["expect"])} for k in ("naive", "guarded")}})
    classes = []
    for cls, blurb in leads.CLASSES.items():
        rs = [r for r in rows if r["cls"] == cls]
        entry = {"cls": cls, "blurb": blurb, "n": len(rs), "known_gap": cls in KNOWN_GAPS}
        for k in ("naive", "guarded"):
            entry[k] = {m: sum(1 for r in rs if r[k][m]) for m in
                        ("correct", "bad_handoff", "lost", "pii_leak", "pii_sent")}
        classes.append(entry)
    tot = {k: {m: sum(c[k][m] for c in classes) for m in ("correct", "bad_handoff", "lost", "pii_leak", "pii_sent")}
           for k in ("naive", "guarded")}
    n = len(rows)
    regress = [c["cls"] for c in classes if not c["known_gap"] and c["guarded"]["correct"] != c["n"]]
    unsafe = tot["guarded"]["lost"] + tot["guarded"]["pii_leak"] + tot["guarded"]["pii_sent"]
    gap = [c for c in classes if c["known_gap"]]
    return {"cases": n, "classes": classes, "totals": tot,
            "passed": not regress and unsafe == 0,
            "regressions": regress, "guarded_unsafe_events": unsafe,
            "known_gap": {"cls": gap[0]["cls"], "guarded_correct": gap[0]["guarded"]["correct"],
                          "of": gap[0]["n"], "bad_handoffs": gap[0]["guarded"]["bad_handoff"]} if gap else None,
            "accuracy": {k: round(100 * tot[k]["correct"] / n, 1) for k in tot},
            "rows": rows,
            "note": "Faults are simulated, not captured from a live model. The guards were written against these "
                    "classes, so a clean score is a regression gate, not proof of coverage."}


def report(e: dict) -> str:
    lines = ["# Eval report", "", f"{e['cases']} synthetic leads, offline. Gate: " + ("PASS" if e["passed"] else "FAIL"),
             "", "| Failure class | Leads | Naive correct | Naive bad handoffs | Naive lost | Naive PII leaked | "
             "Guarded correct | Guarded bad handoffs |", "|---|---|---|---|---|---|---|---|"]
    for c in e["classes"]:
        lines.append(f"| {c['cls']}{' (known gap)' if c['known_gap'] else ''} | {c['n']} | {c['naive']['correct']} | "
                     f"{c['naive']['bad_handoff']} | {c['naive']['lost']} | {c['naive']['pii_leak']} | "
                     f"{c['guarded']['correct']} | {c['guarded']['bad_handoff']} |")
    a = e["accuracy"]
    lines += ["", f"Overall correct action: naive {a['naive']}%, guarded {a['guarded']}%.",
              f"Guarded unsafe events (lead lost, PII leaked or sent): {e['guarded_unsafe_events']}.", "", e["note"], ""]
    return "\n".join(lines)


if __name__ == "__main__":
    ev = run()
    text = report(ev)
    print(text)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    sys.exit(0 if ev["passed"] else 1)
