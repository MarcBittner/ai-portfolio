from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from jenkins_migration import __version__, diff, evaluate, fleet, jenkins, model, narrate, samples

HERE = Path(__file__).parent
app = FastAPI(title="jenkins-pipeline-migration-assistant", version=__version__)
_eval: dict = {}


class ConvertIn(BaseModel):
    sample: str = ""
    fleet_id: int | None = None
    text: str = Field("", max_length=40000)
    add_scans: bool = True
    use_model: bool = False


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/overview")
def overview() -> dict:
    return {"samples": [{"id": k, "title": v["title"]} for k, v in samples.SAMPLES.items()], "gateway_configured": bool(model.gateway_url())}


@app.get("/api/samples/{sid}")
def sample(sid: str) -> dict:
    if sid not in samples.SAMPLES:
        raise HTTPException(404, "no such sample")
    return {"title": samples.SAMPLES[sid]["title"], "text": samples.SAMPLES[sid]["text"]}


@app.get("/api/fleet")
def fleet_() -> dict:
    return fleet.analyse()


@app.get("/api/fleet/{job_id}")
def fleet_job(job_id: int) -> dict:
    if not 0 <= job_id < fleet.N_JOBS:
        raise HTTPException(404, "no such job")
    return {"name": fleet.jobs()[job_id]["name"], "text": fleet.text_of(job_id)}


@app.post("/api/convert")
def convert(body: ConvertIn, request: Request) -> dict:
    if body.sample:
        if body.sample not in samples.SAMPLES:
            raise HTTPException(404, "no such sample")
        text = samples.SAMPLES[body.sample]["text"]
    elif body.fleet_id is not None:
        if not 0 <= body.fleet_id < fleet.N_JOBS:
            raise HTTPException(404, "no such job")
        text = fleet.text_of(body.fleet_id)
    else:
        text = body.text
    if not text.strip():
        raise HTTPException(422, "paste a Jenkinsfile or pick a sample")
    try:
        res = diff.run(text, "converted-pipeline", body.add_scans)
    except jenkins.ParseError as exc:
        return {"ok": False, "error": str(exc)}
    if body.use_model:
        res["first_item"] = narrate.first_item(res, _visitor(request))
    return res


@app.get("/api/eval")
def eval_() -> dict:
    if "r" not in _eval:
        _eval["r"] = evaluate.run()
    return _eval["r"]


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
