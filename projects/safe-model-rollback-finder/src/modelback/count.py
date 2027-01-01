"""All 180 cases (5 nights, 12 earlier versions, 3 ways), the 15 answers of the page, and what a larger
stored set would change. Writes results.json."""

from __future__ import annotations

import json
import time
from pathlib import Path

from . import checker, truth, world

SIZES = (40, 200, 1000, 5000)


def answers(reg: checker.Registry) -> dict:
    out: dict = {}
    for night in world.NIGHTS:
        out[night] = {}
        for way in world.WAYS:
            found = checker.find(reg, night, way)
            for case in found["looked"]:
                case["wrong_in_year"] = truth.wrong(reg.workdir, night, way, case["version"])
            out[night][way] = found
    return out


def count(reg: checker.Registry) -> dict:
    cases = []
    for night in world.NIGHTS:
        for way in world.WAYS:
            for version in range(1, world.LIVE):
                got = checker.check(reg, night, way, version, explain=False)
                cases.append({"night": night, "way": way, "version": version, "loads": got["loads"],
                              "passed": got["passed"], "stop": got["stop"],
                              "wrong": truth.wrong(reg.workdir, night, way, version)})
    loaded = [c for c in cases if c["loads"]]
    same = [c for c in cases if c["wrong"] == 0]
    through = [c for c in cases if c["passed"] and c["wrong"] != 0]
    stopped = [c for c in same if not c["passed"]]
    by_reason: dict[str, int] = {}
    for c in stopped:
        by_reason[c["stop"]] = by_reason.get(c["stop"], 0) + 1
    return {
        "cases": len(cases),
        "loads_without_error": len(loaded),
        "loaded_and_scores_the_same": len([c for c in loaded if c["wrong"] == 0]),
        "scores_the_same": len(same),
        "checker_allows": len([c for c in cases if c["passed"]]),
        "lets_through_wrongly": len(through),
        "through": through,
        "stops_without_need": len(stopped),
        "stops_without_need_by_check": by_reason,
    }


def sizes(reg: checker.Registry) -> list[dict]:
    """The same 180 cases with more records stored per version."""
    year = world.discharges()
    wrong = {(n, w, v): truth.wrong(reg.workdir, n, w, v)
             for n in world.NIGHTS for w in world.WAYS for v in range(1, world.LIVE)}
    table = []
    for size in SIZES:
        stored, weight = {}, 0
        for version in range(1, world.LIVE):
            rows = checker.example_rows(version, size)
            risks = truth.original(reg.workdir, version)[rows]
            records = year.iloc[rows].reset_index(drop=True)
            stored[version] = (records, risks)
            weight += len(records.to_json(orient="records")) + len(json.dumps(risks.tolist()))
        started = time.perf_counter()
        through = sum(
            1 for (n, w, v), bad in wrong.items()
            if checker.check(reg, n, w, v, stored=stored[v], explain=False)["passed"] and bad != 0
        )
        table.append({"size": size, "lets_through_wrongly": through,
                      "kilobytes_per_version": round(weight / (world.LIVE - 1) / 1024),
                      "milliseconds_per_check": round((time.perf_counter() - started) / len(wrong) * 1000, 1)})
    return table


def write(workdir: Path) -> dict:
    import mlflow
    import sklearn

    reg = checker.Registry(workdir)
    results = {
        "library": {"mlflow": mlflow.__version__, "scikit_learn": sklearn.__version__},
        "keep_images": checker.keep_count(),
        "answers": answers(reg),
        "count": count(reg),
        "sizes": sizes(reg),
    }
    (Path(workdir) / "results.json").write_text(json.dumps(results))
    return results
