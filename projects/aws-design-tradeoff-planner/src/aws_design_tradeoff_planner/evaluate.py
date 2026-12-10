"""Hand-labelled briefs: what the reader should extract and which way the planner should go."""
import sys

from . import core

CASES = [
    ("Peak 300 rps, 50 GB. 99.9% uptime. Budget $4k a month, 3 engineers.",
     {"peak_rps": 300, "data_gb": 50, "availability": 99.9, "budget_usd": 4000, "engineers": 3}, "recommend"),
    ("An internal tool: 5 requests per second, 10 GB, can be down for 1 day and lose 1 day of data. $500 a month, 1 engineer.",
     {"peak_rps": 5, "data_gb": 10, "rto_min": 1440, "rpo_min": 1440, "budget_usd": 500, "engineers": 1}, "recommend"),
    ("Claims system under HIPAA, 2 TB. RTO 4 hours, RPO 1 hour. $15,000 monthly and 4 engineers.",
     {"data_gb": 2000, "rto_min": 240, "rpo_min": 60, "budget_usd": 15000, "engineers": 4, "compliance": ["HIPAA"]}, "recommend"),
    ("We must withstand a region failure and recover within 30 minutes. 400 rps. $12,000 a month, 5 engineers.",
     {"region_survival": True, "rto_min": 30, "peak_rps": 400, "budget_usd": 12000, "engineers": 5}, "recommend"),
    ("PCI checkout, 99.99% uptime, 700 requests per second, budget $900, 1 engineer.",
     {"compliance": ["PCI"], "availability": 99.99, "peak_rps": 700, "budget_usd": 900, "engineers": 1}, "push back"),
    ("We want 99.999% uptime. Budget $100,000 a month, 20 engineers.",
     {"availability": 99.999, "budget_usd": 100000, "engineers": 20}, "push back"),
    ("Survive a region outage with zero data loss. Budget $2,000, 2 engineers.",
     {"region_survival": True, "rpo_min": 0, "budget_usd": 2000, "engineers": 2}, "push back"),
]


def run() -> dict:
    rows = []
    for brief, expected, verdict in CASES:
        got = core.parse_brief(brief)
        req, _ = core.merge(got)
        rows.append({"brief": brief, "read_ok": got == expected, "verdict_ok": core.plan(req)["verdict"] == verdict,
                     "expected": verdict})
    per = {}
    for v in ("recommend", "push back"):
        sub = [r for r in rows if r["expected"] == v]
        per[v] = f"{sum(r['verdict_ok'] for r in sub)}/{len(sub)}"
    return {"cases": len(rows), "briefs_read_correctly": f"{sum(r['read_ok'] for r in rows)}/{len(rows)}",
            "verdicts": per, "rows": rows}


if __name__ == "__main__":
    result = run()
    for row in result["rows"]:
        print("ok  " if row["read_ok"] and row["verdict_ok"] else "FAIL", row["brief"])
    print(result["briefs_read_correctly"], result["verdicts"])
    sys.exit(0 if all(r["read_ok"] and r["verdict_ok"] for r in result["rows"]) else 1)
