from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse

from . import case, draft, pilot, signals


@asynccontextmanager
async def lifespan(app: FastAPI):
    pilot.scored()
    yield


app = FastAPI(title="Predictive maintenance pilot to contract", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/signal")
def signal(motor: int = Query(ge=1, le=pilot.PILOT_MOTORS), week: int = Query(ge=1, le=pilot.WEEKS)):
    x = pilot.pilot_signal(motor, week)
    _, hz, amp = signals.envelope_spectrum(x)
    keep = hz <= 600
    problem = signals.data_problem(x)
    score = pilot.scored()["motors"][motor - 1]["weeks"][week - 1]["score"]
    return {"motor": pilot.motor_id(motor), "week": week, "problem": problem,
            "score": None if score is None else round(score, 2),
            "waveform": [round(float(v), 3) for v in x[:2400]], "fs": signals.FS,
            "hz": [float(v) for v in hz[keep]], "amp": [round(float(v), 5) for v in amp[keep]],
            "bpfo": round(signals.BPFO, 1), "bpfi": round(signals.BPFI, 1)}


@app.post("/api/case")
def assess(terms: case.Terms):
    if terms.planned_cost > terms.failure_cost:
        raise HTTPException(422, "A planned replacement cannot cost more than a failure in service")
    return case.assess(terms)


@app.post("/api/readout")
def readout(terms: case.Terms, request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:40]
    return draft.readout(terms, visitor)
