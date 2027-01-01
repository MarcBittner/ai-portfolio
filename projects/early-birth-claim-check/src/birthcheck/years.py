"""200 invented years in which the program does nothing and 200 in which it helps.

Each is one plan shaped like plan A, from its own random start. `python -m birthcheck.years`
writes years.json; it takes some minutes, so its result is kept in the project.
"""

import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from birthcheck import check, compare, generator, tables, truth

PATH = Path(__file__).parent / "years.json"
YEARS = 200
STARTS = {"nothing": 1000, "helps": 5000}  # random starts; the page's own is generator.PAGE_SEED


def one_year(arm: str, seed: int) -> dict:
    plan = generator.PLANS[0]
    if arm == "nothing":
        plan = generator.nothing(plan)
    raw, latent = generator.make(plans=(plan,), seed=seed)
    with tempfile.TemporaryDirectory() as work:
        frames = tables.run(raw, Path(work))
    claim = check.last_quarter_claim(frames["first_talk"])["diff"]
    out = {"arm": arm, "seed": seed}
    for how, frame in frames.items():
        result = check.plan_check(frame, claim)
        matched = [p for p in result["matched"].pairs if frame["outcome"].iat[p.member] == "birth"]
        rows = [p.member for p in matched]
        true = truth.true_difference(
            latent["A"], frame["person_id"].to_numpy()[rows], frame["member_day"].to_numpy()[rows], how, seed
        )
        naive = compare.last_quarters_way(frame, check.SEED)
        out[how] = {
            "diff": round(result["diff"], 4),
            "low": round(result["low"], 4),
            "high": round(result["high"], 4),
            "true": round(true, 4),
            "worst_gap": round(result["worst"][1], 4),
            "verdict": result["verdict"],
            "naive_diff": round(naive["diff"], 4),
            "naive_high": round(naive["high"], 4),
        }
    return out


def counts(records: list, how: str) -> dict:
    nothing = [r[how] for r in records if r["arm"] == "nothing"]
    helps = [r[how] for r in records if r["arm"] == "helps"]
    every = nothing + helps
    return {
        "nothing_years": len(nothing),
        "helps_years": len(helps),
        "sent_wrongly": sum(r["verdict"] == "send" for r in nothing),
        "found": sum(r["verdict"] == "send" for r in helps),
        "range_held": sum(r["low"] <= r["true"] <= r["high"] for r in every),
        "all_years": len(every),
        "last_quarter_sent_wrongly": sum(r["naive_high"] < 0 for r in nothing),
        "true_gain": sum(r["true"] for r in helps) / len(helps),
    }


def main(workers: int) -> None:
    jobs = [(arm, start + i) for arm, start in STARTS.items() for i in range(YEARS)]
    with ProcessPoolExecutor(workers) as pool:
        records = list(pool.map(one_year, *zip(*jobs, strict=True)))
    lines = ",\n".join(json.dumps(r, separators=(",", ":")) for r in records)
    PATH.write_text(f"[\n{lines}\n]\n")
    for how in tables.DEFINITIONS:
        print(how, counts(records, how))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
