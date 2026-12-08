"""Compare every strategy over three ledgers. Gate: the routed strategy must beat the naive swarm and the single agent on F1."""

from __future__ import annotations

import math
import sys
from pathlib import Path

from . import data, policy
from .orchestrator import STRATEGIES, run

SEEDS = (7, 11, 23)
KEYS = ("tp", "fp", "fn", "precision", "recall", "f1", "usd", "usd_per_true", "seconds", "agents")


def compare(seeds: tuple[int, ...] = SEEDS) -> dict:
    per: dict[str, list[dict]] = {k: [] for k in STRATEGIES}
    for seed in seeds:
        recs = data.generate(seed)
        truth = policy.find_violations(recs)
        for key, strat in STRATEGIES.items():
            per[key].append(run(strat, recs, truth, seed))
    rows = []
    for key, runs in per.items():
        row = {"key": key, "title": STRATEGIES[key].title}
        for k in KEYS:
            row[k] = round(math.fsum(r[k] or 0 for r in runs) / len(runs), 4)
        row["waves_run"] = round(math.fsum(r["waves_run"] for r in runs) / len(runs), 1)
        rows.append(row)
    return {"seeds": list(seeds), "rows": rows, "gate": gate(rows)}


def gate(rows: list[dict]) -> dict:
    by = {r["key"]: r for r in rows}
    checks = {
        "routed_f1_beats_naive": by["routed"]["f1"] > by["naive"]["f1"],
        "routed_f1_beats_single": by["routed"]["f1"] > by["single"]["f1"],
        "routed_recall_at_least_90": by["routed"]["recall"] >= 0.90,
        "routed_precision_at_least_90": by["routed"]["precision"] >= 0.90,
        "routed_cheaper_than_single": by["routed"]["usd"] < by["single"]["usd"],
    }
    return {"checks": checks, "passed": all(checks.values())}


def markdown(res: dict) -> str:
    out = [f"# Eval report\n\nSeeds {res['seeds']}, mean over ledgers of about 6,300 lines. Costs use an illustrative price table.\n",
           "| strategy | precision | recall | F1 | USD | USD per true | agents | seconds |", "|---|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        out.append(f"| {r['title']} | {r['precision']} | {r['recall']} | {r['f1']} | {r['usd']} | {r['usd_per_true']} | {r['agents']} | {r['seconds']} |")
    out.append("\nGate:\n")
    out += [f"- {k}: {'pass' if v else 'FAIL'}" for k, v in res["gate"]["checks"].items()]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    result = compare()
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(markdown(result))
    print(markdown(result))
    sys.exit(0 if result["gate"]["passed"] else 1)
