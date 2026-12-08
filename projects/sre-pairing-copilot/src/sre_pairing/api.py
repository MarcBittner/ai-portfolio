from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from sre_pairing import __version__, evaluate, iac, incident, jvm, model, narrate, scenarios

HERE = Path(__file__).parent
app = FastAPI(title="sre-pairing-copilot", version=__version__)
_eval: dict = {}


class IncidentIn(BaseModel):
    scenario: str
    use_model: bool = False


class TextIn(BaseModel):
    sample: str = ""
    text: str = Field("", max_length=60000)
    use_model: bool = False


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def _pick(body: TextIn, samples: dict) -> str:
    if body.sample:
        if body.sample not in samples:
            raise HTTPException(404, "no such sample")
        return samples[body.sample]["text"]
    if not body.text.strip():
        raise HTTPException(422, "paste text or pick a sample")
    return body.text


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/overview")
def overview() -> dict:
    return {"scenarios": scenarios.listing(), "services": scenarios.SERVICES, "tenants": scenarios.TENANTS_TOTAL,
            "jvm_samples": [{"id": k, "title": v["title"]} for k, v in jvm.SAMPLES.items()], "iac_samples": [{"id": k, "title": v["title"]} for k, v in iac.SAMPLES.items()],
            "gateway_configured": bool(model.gateway_url())}


@app.post("/api/incident")
def do_incident(body: IncidentIn, request: Request) -> dict:
    if body.scenario not in scenarios.SCENARIOS:
        raise HTTPException(404, "no such scenario")
    return incident.with_summary(body.scenario, body.use_model, _visitor(request))


@app.get("/api/samples/{kind}/{sid}")
def sample(kind: str, sid: str) -> dict:
    src = {"jvm": jvm.SAMPLES, "iac": iac.SAMPLES}.get(kind)
    if src is None or sid not in src:
        raise HTTPException(404, "no such sample")
    return {"title": src[sid]["title"], "text": src[sid]["text"]}


@app.post("/api/jvm")
def do_jvm(body: TextIn, request: Request) -> dict:
    res = jvm.analyse(_pick(body, jvm.SAMPLES))
    if body.use_model and res["ok"]:
        res["first_look"] = narrate.first_look(res, _visitor(request))
    return res


@app.post("/api/iac")
def do_iac(body: TextIn, request: Request) -> dict:
    res = iac.review(_pick(body, iac.SAMPLES))
    if body.use_model and res["ok"]:
        res["first_look"] = narrate.first_look(res, _visitor(request))
    return res


@app.get("/api/eval")
def eval_() -> dict:
    if "r" not in _eval:
        _eval["r"] = evaluate.run()
    return _eval["r"]


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
