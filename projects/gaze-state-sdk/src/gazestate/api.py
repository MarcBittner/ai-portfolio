import time
from pathlib import Path

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import _core, auth, recordings, reference

app = FastAPI(title="Gaze state API", version="1.0.0")
INDEX = Path(__file__).parent / "static" / "index.html"
FIELDS = ("start_ms", "samples", "rate_hz", "lost_fraction", "fixations", "mean_fixation_ms",
          "saccades", "state", "withheld")


class Sample(BaseModel):
    t_ms: float
    x_deg: float = 0.0
    y_deg: float = 0.0
    valid: bool = True


class Session(BaseModel):
    samples: list[Sample] = Field(min_length=2, max_length=20000)


class TokenRequest(BaseModel):
    client: str


def require_analyze(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "bearer token required")
    try:
        claims = auth.verify(authorization[7:])
    except jwt.InvalidTokenError as exc:
        raise HTTPException(401, f"token rejected: {exc}") from exc
    if "sessions:analyze" not in claims.get("scope", "").split():
        raise HTTPException(403, "token lacks the sessions:analyze scope")
    return claims


def same(native, ref):
    return len(native) == len(ref) and all(
        abs(a[k] - b[k]) < 1e-6 if isinstance(b[k], float) else a[k] == b[k]
        for a, b in zip(native, ref, strict=True)
        for k in FIELDS
    )


def run(samples):
    events, windows, micros = _core.analyze(samples)
    native = [{k: getattr(w, k) for k in FIELDS} for w in windows]
    started = time.perf_counter()
    ref_events, ref_windows = reference.analyze(samples)
    ref_micros = (time.perf_counter() - started) * 1e6
    return {
        "samples": len(samples),
        "events": events,
        "windows": native,
        "core_micros": round(micros, 1),
        "reference_micros": round(ref_micros, 1),
        "matches_reference": events == ref_events and same(native, ref_windows),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(INDEX)


@app.get("/v1/recordings")
def list_recordings():
    specs = recordings.RECORDINGS.items()
    return [{"id": key, "name": spec["name"], "hz": spec["hz"]} for key, spec in specs]


@app.get("/v1/recordings/{recording_id}")
def analyze_recording(recording_id: str):
    if recording_id not in recordings.RECORDINGS:
        raise HTTPException(404, "unknown recording")
    samples = recordings.generate(recording_id)
    return {**run(samples), "trace": [[s[0], s[1], s[3]] for s in samples]}


@app.post("/v1/token")
def token(body: TokenRequest):
    if body.client not in auth.CLIENTS:
        raise HTTPException(404, "unknown demo client")
    return {"access_token": auth.issue(body.client), "scope": auth.CLIENTS[body.client]["scope"]}


@app.post("/v1/sessions/analyze", dependencies=[Depends(require_analyze)])
def analyze_session(session: Session):
    samples = [(s.t_ms, s.x_deg, s.y_deg, s.valid) for s in session.samples]
    try:
        return run(samples)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
