import io
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field

from . import study as st
from .synth import GRADES
from .vision import line_mask

studies: dict[str, st.Study] = {}


def load(study_id: str) -> st.Study:
    if study_id not in st.STUDIES:
        raise HTTPException(404, "No such study")
    if study_id not in studies:
        studies[study_id] = st.Study(study_id)
    return studies[study_id]


@asynccontextmanager
async def lifespan(_: FastAPI):
    for study_id in st.STUDIES:
        load(study_id)
    yield


app = FastAPI(title="Trial photo grade review", lifespan=lifespan)


class Decision(BaseModel):
    action: str = Field(pattern="^(confirmed|corrected|excluded)$")
    grade: int | None = None
    reason: str = Field(max_length=300)


def public(s: st.Study, r: dict) -> dict:
    """What a reviewer may see: never the treatment arm."""
    keys = ("id", "subject", "site", "visit", "date", "investigator", "model", "confidence", "quality", "flags")
    return {**{k: r[k] for k in keys}, "status": s.status(r), "decision": s.decisions.get(r["id"])}


def record(s: st.Study, record_id: str) -> dict:
    if record_id not in s.by_id:
        raise HTTPException(404, "No such record")
    return s.by_id[record_id]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/studies")
def list_studies():
    return [{"id": k, "title": v["title"]} for k, v in st.STUDIES.items()]


@app.get("/api/studies/{study_id}")
def get_study(study_id: str):
    s = load(study_id)
    g = st.grader()
    queue = sorted(
        (r for r in s.rows if r["flags"]),
        key=lambda r: (s.status(r) != "open", min(st.SEVERITY[f["severity"]] for f in r["flags"]), r["id"]),
    )
    return {
        "id": study_id,
        "grades": GRADES,
        "kpis": s.kpis(),
        "queue": [public(s, r) for r in queue],
        "missing": s.missing,
        "results": s.results(),
        "audit": list(s.decisions.values()),
        "model": {"agreement": g.agreement, "kappa": g.kappa, "train": g.n_train, "test": g.n_test},
    }


@app.get("/api/studies/{study_id}/photos/{record_id}.png")
def get_photo(study_id: str, record_id: str, lines: bool = False):
    img = st.image(record(load(study_id), record_id))
    rgb = np.stack([img, img, img], axis=-1)
    rgb = (rgb * np.array([1.0, 0.84, 0.74])).astype(np.uint8)
    if lines:
        rgb[line_mask(img)] = (0, 110, 255)
    out = io.BytesIO()
    Image.fromarray(rgb).save(out, "PNG")
    return Response(out.getvalue(), media_type="image/png")


@app.post("/api/studies/{study_id}/records/{record_id}/decision")
def post_decision(study_id: str, record_id: str, body: Decision):
    s = load(study_id)
    record(s, record_id)
    try:
        return s.decide(record_id, body.action, body.grade, body.reason)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/studies/{study_id}/dataset.csv")
def dataset(study_id: str):
    try:
        text = load(study_id).dataset_csv()
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    headers = {"Content-Disposition": f'attachment; filename="{study_id}-analysis.csv"'}
    return Response(text, media_type="text/csv", headers=headers)


@app.post("/api/reset")
def reset():
    studies.clear()
    for study_id in st.STUDIES:
        load(study_id)
    return {"status": "reset"}
