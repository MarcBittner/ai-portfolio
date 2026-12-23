from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from . import bundle, data, diagnose, plan, record, rehearse

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Fielded kit update desk")


class Update(BaseModel):
    kit: str
    fixes: list[str] = Field(default_factory=list, max_length=10)
    technician: str = Field(default="", max_length=80)


class Output(BaseModel):
    text: str = Field(max_length=20000)


def guard(fn, *args):
    try:
        return fn(*args)
    except KeyError as exc:
        raise HTTPException(404, f"unknown kit {exc}") from exc


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/kits")
def kits():
    return {"version": data.VERSION, "kits": data.KITS}


@app.post("/api/plan")
def make_plan(u: Update):
    return guard(plan.plan, u.kit, u.fixes)


@app.post("/api/bundle")
def make_bundle(u: Update):
    body = guard(bundle.zipped, u.kit, u.fixes)
    return Response(body, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="update-{u.kit}.zip"'})


@app.post("/api/script")
def script(u: Update):
    return PlainTextResponse(guard(bundle.files, u.kit, u.fixes)["deploy.sh"])


@app.post("/api/run")
def run(u: Update):
    return guard(rehearse.rehearse, u.kit, u.fixes)


@app.post("/api/record")
def make_record(u: Update):
    return PlainTextResponse(guard(record.record, u.kit, u.fixes, u.technician))


@app.post("/api/diagnose")
def make_diagnosis(o: Output):
    return {"findings": diagnose.diagnose(o.text)}
