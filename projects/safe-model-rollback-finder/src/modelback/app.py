"""The page. It reads the results of the run made when the image was built; it changes nothing."""

from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

STATIC = Path(__file__).parent / "static"
FALLBACK = "No risk score tonight: nurses work from the plain discharge list, as the hospital has agreed."


class Ask(BaseModel):
    night: Literal["n1", "n2", "n3", "n4", "n5"]
    way: Literal["model", "model_code", "model_code_image"]


def _versions(numbers: list[int]) -> str:
    if len(numbers) == 1:
        return f"Version {numbers[0]}"
    return "Versions " + ", ".join(map(str, numbers[:-1])) + f" and {numbers[-1]}"


def per_thousand(wrong: int, year: int) -> str:
    share = wrong * 1000 / year
    return "fewer than 1 of 1,000" if share < 0.5 else f"{int(share + 0.5):,} of 1,000"


def _passed_over(case: dict, year: int) -> dict:
    stored = f"{case['mismatches']} of {case['examples']} stored example patients"
    status = {
        "replay": f"Loads without an error, but {stored} {'gets' if case['mismatches'] == 1 else 'get'} a different risk.",
        "loads": "Does not run.",
        "fingerprint": "Not the registered file.",
    }.get(case["stop"], "Not allowed.")
    reason = case["reason"]
    if case["stop"] == "replay" and 0 < len(case["hospitals"]) < 3:
        names = " and ".join(case["hospitals"])
        reason += f" Only patients of hospital{'s' if len(case['hospitals']) > 1 else ''} {names} differ."
    wrong = case["wrong_in_year"]
    if wrong is None:
        truth = "these pieces cannot be run at all."
    elif wrong == 0:
        truth = "it would in fact give every patient the same risk. A rule stops it, not a wrong number."
    else:
        truth = f"it would give {per_thousand(wrong, year)} patients a wrong risk."
    return {"version": case["version"], "status": status, "reason": reason, "truth": truth}


def present(results: dict, night: str, way: str) -> dict:
    meta = results["meta"]
    found = results["answers"][night][way]
    year = meta["year"]
    chosen = found["chosen"]
    over = [c for c in found["looked"] if not c["passed"]]
    numbers = sorted(c["version"] for c in over)
    if chosen:
        headline = f"Version {chosen} can go back in."
        if numbers:
            headline += f" {_versions(numbers)} cannot."
        case = found["looked"][-1]
        sentence = (f"All {case['examples']} stored example patients get the same risk as on the day version {chosen} "
                    "was released, and every other check passed.")
        wrong = case["wrong_in_year"]
        if wrong == 0:
            truth = f"all {year:,} patients get the same risk. The checker was right."
        else:
            truth = (f"{per_thousand(wrong, year)} patients would still get a different risk. The checker missed it: "
                     "none of the stored examples has the rare result that goes wrong.")
    else:
        headline, sentence, truth = "No version can safely go back in.", FALLBACK, ""
    return {
        "chosen": chosen,
        "headline": headline,
        "sentence": sentence,
        "truth": truth,
        "passed_over": [_passed_over(c, year) for c in over],
        "command": found.get("command"),
    }


def record(results: dict, night: str, way: str) -> dict:
    """What an auditor reads: who asked, when, every version looked at and each check on it."""
    tonight = next(n for n in results["meta"]["nights"] if n["id"] == night)
    date = tonight["date"]
    return {
        "asked_by": "On-call platform engineer (this demo has no sign-in)",
        "asked_at": dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "night": date,
        "goes_back": results["meta"]["ways"][way],
        "library": results["library"],
        "feed_changes": tonight["changes"],
        "versions": [
            {k: c[k] for k in ("version", "released", "passed", "approved_by", "approved_on", "checks")}
            for c in results["answers"][night][way]["looked"]
        ],
    }


def create_app(path: str | Path | None = None) -> FastAPI:
    source = Path(path or os.environ.get("RESULTS", ".build/registry/results.json"))
    results = json.loads(source.read_text())
    app = FastAPI(title="Safe model rollback finder", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/start")
    def start() -> dict:
        return {**results["meta"], "library": results["library"], "count": results["count"],
                "sizes": results["sizes"]}

    @app.post("/api/way-back")
    def way_back(ask: Ask) -> dict:
        return {**present(results, ask.night, ask.way), "record": record(results, ask.night, ask.way)}

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
