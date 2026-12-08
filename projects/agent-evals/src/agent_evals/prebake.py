"""Regenerate data/findings.json from the offline default comparison.

    python -m agent_evals.prebake
"""

import json
from pathlib import Path

from agent_evals.bench import Config, compare, default_configs, run_config

OUT = Path(__file__).parent / "data" / "findings.json"
K, SEED = 5, 7


def _row(r: dict) -> dict:
    return {"key": r["key"], "success_rate": r["metrics"]["success_rate"],
            "pass_k": r["metrics"]["pass_k"], "traj_f1": r["metrics"]["traj_f1"],
            "failed_calls": r["metrics"]["failed_calls"],
            "usd_per_run": r["cost"]["usd_per_run"],
            "usd_per_success": r["cost"]["usd_per_success"]}


def build() -> dict:
    board = compare(default_configs(), k=K, seed=SEED)
    by = {r["key"]: r for r in board}
    rule = run_config(Config("rule", 4, "rich"), k=1)
    unsolved = [{"id": t["id"], "question": t["question"], "traj_f1": t["traj_f1"]}
                for t in rule["per_task"] if t["successes"] == 0]
    return {
        "k": K, "seed": SEED, "n_configs": len(board),
        "board": [_row(r) for r in board],
        "findings": [
            {"title": "pass^k is much harsher than average success",
             "rows": [_row(by[k]) for k in ("llm|steps4|rich", "llm|steps4|terse")],
             "note": "A config can pass most single runs and still fail the "
                     "same task on at least one of k runs; pass^k counts only tasks "
                     "that pass every time."},
            {"title": "Richer tool descriptions cost prompt tokens and buy reliability",
             "rows": [_row(by[k]) for k in ("llm|steps8|terse", "llm|steps8|rich")],
             "note": "Same planner and budget; only the description text differs."},
            {"title": "A deterministic rule planner is cheap, repeatable and capped",
             "rows": [_row(by["rule|steps4|terse"]), _row(by["llm|steps4|rich"])],
             "note": "The rule planner never varies across seeds, but it cannot solve "
                     f"{len(unsolved)} of 30 tasks: "
                     + ", ".join(u["id"] for u in unsolved) + "."},
        ],
        "rule_unsolved": unsolved,
    }


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
