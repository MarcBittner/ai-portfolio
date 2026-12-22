import base64
import io
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

from . import detector, drawings, release, solid

STATIC = Path(__file__).parent / "static"
MAX_UPLOAD = 2_000_000

app = FastAPI(title="Drawing to editable 3D model")
registry = release.Registry()
SAMPLES = drawings.samples()


def png(image: np.ndarray) -> str:
    buf = io.BytesIO()
    Image.fromarray((255 - np.clip(image, 0, 1) * 255).astype(np.uint8)).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def build(image: np.ndarray, width_mm: float, thickness_mm: float) -> dict:
    try:
        x0, y0, x1, y1 = detector.find_outline(image)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    scale = width_mm / (x1 - x0)
    holes, confidence = [], []
    found = release.read_holes(registry.active, image)
    for h, p in sorted(found, key=lambda f: (round(f[0].y / 15), f[0].x)):
        if x0 < h.x < x1 and y0 < h.y < y1:
            holes.append(solid.Feature(x=(h.x - x0) * scale, y=(y1 - h.y) * scale, diameter=2 * h.r * scale))
            confidence.append({"network": p, "ink_on_circle": detector.ring_support(image, h)})
    try:
        part = solid.Part(width=width_mm, height=(y1 - y0) * scale, thickness=thickness_mm, holes=holes)
    except ValueError as e:
        raise HTTPException(422, f"The drawing does not give a buildable part: {e}") from e
    return {
        "model_version": registry.active,
        "part": part.model_dump(),
        "confidence": confidence,
        "frame": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
        **describe(part),
    }


def describe(part: solid.Part) -> dict:
    return {"volume_cm3": solid.volume(part) / 1000, "warnings": solid.warnings(part)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/samples")
def samples():
    return [
        {"id": k, "name": d.name, "width_mm": d.plate_width_mm, "thickness_mm": d.thickness_mm, "image": png(d.image)}
        for k, d in SAMPLES.items()
    ]


class Request3D(BaseModel):
    sample: str


@app.post("/api/build")
def build_sample(req: Request3D):
    d = SAMPLES.get(req.sample)
    if not d:
        raise HTTPException(404, "Unknown sample drawing.")
    return build(d.image, d.plate_width_mm, d.thickness_mm)


@app.post("/api/upload")
async def upload(request: Request, width_mm: float, thickness_mm: float):
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_UPLOAD:
            raise HTTPException(413, "Drawing is larger than 2 MB.")
    try:
        img = Image.open(io.BytesIO(bytes(body)))
        if img.width * img.height > 4_000_000:
            raise HTTPException(413, "Drawing has too many pixels.")
        img = img.convert("L")
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        raise HTTPException(422, "That file is not a readable image.") from e
    fit = min(drawings.WIDTH / img.width, drawings.HEIGHT / img.height)
    if fit < 1:
        img = img.resize((int(img.width * fit), int(img.height * fit)))
    ink = 1 - np.asarray(img, np.float32) / 255
    canvas = np.zeros((drawings.HEIGHT, drawings.WIDTH), np.float32)
    canvas[: ink.shape[0], : ink.shape[1]] = ink
    if not (5 < width_mm <= 2000 and 0.2 < thickness_mm <= 300):
        raise HTTPException(422, "Width must be 5 to 2000 mm and thickness 0.2 to 300 mm.")
    return {**build(canvas, width_mm, thickness_mm), "image": png(canvas)}


@app.post("/api/model")
def rebuild(part: solid.Part):
    return {"part": part.model_dump(), **describe(part)}


@app.post("/api/export/{kind}")
def export(kind: str, part: solid.Part):
    writers = {"scad": solid.to_openscad, "stl": solid.to_stl}
    if kind not in writers:
        raise HTTPException(404, "Export scad or stl.")
    disposition = f'attachment; filename="part.{kind}"'
    return PlainTextResponse(writers[kind](part), headers={"Content-Disposition": disposition})


@app.get("/api/releases")
def releases():
    return registry.state()


def known(version: str) -> str:
    if version not in release.VERSIONS:
        raise HTTPException(404, "Unknown model version.")
    return version


@app.post("/api/releases/{version}/check")
def check(version: str):
    return registry.check(known(version))


def change(action):
    try:
        action()
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    return registry.state()


@app.post("/api/releases/{version}/promote")
def promote(version: str):
    known(version)
    return change(lambda: registry.promote(version))


@app.post("/api/releases/rollback")
def rollback():
    return change(registry.rollback)


@app.post("/api/reset")
def reset():
    registry.reset()
    return registry.state()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
