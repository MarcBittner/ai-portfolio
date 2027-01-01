"""Serves the recorded runs. Nothing is trained here and nothing is kept about a visitor."""

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

HERE = Path(__file__).parent
WAYS = {"ranked": "Traced back from the wrong answers", "loss": "Highest training error at the end",
        "text": "Wording closest to the failed requests"}
MEASURES = ("right", "moves_right", "deleted")


def _read(name: str):
    return json.loads((HERE / "results" / f"{name}.json").read_text())


RUNS, LEFT_OUT, TIMINGS = _read("runs"), _read("left_out"), _read("timings")
META = RUNS["meta"]

app = FastAPI(title="Bad training example tracer", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    sizes = META["sizes"]
    return {
        "numbers": META["numbers"], "proposed": META["proposed"], "trainings": META["trainings"],
        "seeds": META["seeds"], "sizes": sizes, "moves": META["moves_in_testing"],
        "planted": sum(META["planted"].values()), "decoys": META["decoys"], "weights": META["weights"],
        "adapter_weights": META["adapter_weights"], "example": RUNS["example"], "timings": TIMINGS,
    }


@app.get("/api/result")
def result(left_out: int):
    if left_out not in META["numbers"]:
        raise HTTPException(422, f"Choose one of {', '.join(map(str, META['numbers']))}.")
    entry = RUNS["numbers"][str(left_out)]
    new = RUNS["numbers"]["0"]["ranked"]["testing"]
    after = entry["ranked"]["testing"]

    def verdict(measure: str) -> str:
        if not entry["gain"][measure]:
            return "same"
        less_is_better = measure == "deleted"
        return "better" if (after[measure]["middle"] < new[measure]["middle"]) == less_is_better else "worse"

    def row(way: str) -> dict:
        cell = entry[way]
        return {"way": WAYS[way], "planted": cell["planted"], "decoys": cell["decoys"],
                **{m: cell["testing"][m] for m in MEASURES}}

    rows = [row(way) for way in WAYS]
    example = RUNS["example"]
    return {
        "left_out": left_out, "old": RUNS["old"], "new": new, "repaired": after,
        "verdicts": {m: verdict(m) for m in MEASURES},
        "planted": entry["ranked"]["planted"], "decoys": entry["ranked"]["decoys"], "ways": rows,
        "better_elsewhere": _better_elsewhere(rows) if left_out else [],
        "example_now": {"answer": example["repaired"][str(left_out)],
                        "right": example["right_for_repaired"][str(left_out)]},
        "examples": LEFT_OUT[:left_out],
    }


def _better_elsewhere(rows: list[dict]) -> list[str]:
    """Where one of the two simpler ways beats the traced one, in the middle of the runs."""
    ours, said = rows[0], []
    names = {"right": "right answers overall", "moves_right": "right moves", "deleted": "fewer deletions by mistake"}
    for other in rows[1:]:
        wins = [names[m] for m in MEASURES
                if (other[m]["middle"] < ours[m]["middle"] if m == "deleted" else other[m]["middle"] > ours[m]["middle"])]
        if wins:
            said.append(f"{other['way']} does better on: {', '.join(wins)}.")
    return said


@app.get("/")
def page():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
