from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import appcontrol, detections, policy

STATIC = Path(__file__).parent / "static"
Names = Annotated[list[str], Query()]
app = FastAPI(title="access-decision-trace")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/signins")
def signins():
    return policy.overview()


@app.get("/api/signins/{signin_id}")
def trace(signin_id: str, fixed: Names = ()):
    try:
        return policy.decide(signin_id, set(fixed))
    except KeyError:
        raise HTTPException(404, "unknown sign-in") from None


@app.get("/api/appcontrol/{ring}")
def appcontrol_preview(ring: str, allow: Names = ()):
    try:
        return appcontrol.preview(ring, set(allow))
    except KeyError:
        raise HTTPException(404, "unknown ring") from None


@app.post("/api/appcontrol/{ring}/block")
def appcontrol_block(ring: str, allow: Names = ()):
    try:
        return appcontrol.policy_document(ring, set(allow))
    except KeyError:
        raise HTTPException(404, "unknown ring") from None
    except ValueError as error:
        raise HTTPException(409, str(error)) from None


@app.get("/api/detections")
def detection_run():
    return detections.evaluate()
