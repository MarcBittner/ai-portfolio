import json
import re
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import agent, engine, llm, vendors

app = FastAPI(title="hris-config-sync-desk")
STATIC = Path(__file__).parent / "static"
SPACES: OrderedDict[str, engine.Workspace] = OrderedDict()
_LOCK = threading.Lock()


def space(sid: str) -> engine.Workspace:
    if not re.fullmatch(r"[A-Za-z0-9-]{1,40}", sid):
        raise HTTPException(422, "bad session id")
    with _LOCK:
        ws = SPACES.setdefault(sid, engine.Workspace())
        SPACES.move_to_end(sid)
        while len(SPACES) > 200:
            SPACES.popitem(last=False)
    return ws


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


class HeldIn(BaseModel):
    connector: str
    employee_id: str
    use_model: bool = True


class FixIn(BaseModel):
    connector: str
    config: dict
    why: str = ""


class DraftIn(BaseModel):
    samples: str
    use_model: bool = True


class ConnectorIn(BaseModel):
    config: dict


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(x_session: str = Header("default")):
    return {**space(x_session).snapshot(), "gateway": bool(llm.gateway_url()), "ats_sample": vendors.ATS_SAMPLE}


@app.post("/api/reset")
def reset(x_session: str = Header("default")):
    with _LOCK:
        SPACES.pop(x_session, None)
    return space(x_session).snapshot()


@app.post("/api/run/{name}")
def run(name: str, x_session: str = Header("default")):
    ws = space(x_session)
    if name not in ws.configs:
        raise HTTPException(404, "no such connector")
    return {"run": ws.run(name), **ws.snapshot()}


@app.get("/api/trace/{eid}")
def trace(eid: str, x_session: str = Header("default")):
    ws = space(x_session)
    return {
        "employee_id": eid,
        "record": ws.store.get(eid),
        "owners": ws.owner.get(eid, {}),
        "trace": ws.traces.get(eid, []),
    }


@app.post("/api/explain")
def explain(body: HeldIn, request: Request, x_session: str = Header("default")):
    ws = space(x_session)
    held = ws.held.get((body.connector, body.employee_id))
    if not held:
        raise HTTPException(404, "that record is not held")
    out = agent.explain_held(held, ws.configs[body.connector], body.use_model, _visitor(request))
    if out["fix"]:
        out["dry_run"] = ws.dry_run(body.connector, out["fix"]["config"])
    return out


@app.post("/api/apply-fix")
def apply_fix(body: FixIn, x_session: str = Header("default")):
    ws = space(x_session)
    if body.connector not in ws.configs:
        raise HTTPException(404, "no such connector")
    check = ws.dry_run(body.connector, body.config)
    if not check["fixed"] or check["changed_good_records"]:
        raise HTTPException(409, {"reason": "fix does not pass the dry run", "dry_run": check})
    ws.replace_config(body.connector, body.config, body.why or "approved in the desk")
    return ws.snapshot()


@app.post("/api/draft")
def draft(body: DraftIn, request: Request):
    try:
        samples = json.loads(body.samples)
    except ValueError as e:
        raise HTTPException(422, f"samples are not JSON: {e}") from e
    if isinstance(samples, dict):
        samples = [samples]
    if not (isinstance(samples, list) and samples and all(isinstance(s, dict) for s in samples)) or len(samples) > 20:
        raise HTTPException(422, "give 1-20 JSON objects")
    if len(body.samples) > 20_000:
        raise HTTPException(422, "samples too large")
    return agent.draft_connector(samples, body.use_model, _visitor(request))


@app.post("/api/connector")
def add_connector(body: ConnectorIn, x_session: str = Header("default")):
    ws = space(x_session)
    cfg = body.config
    fields = cfg.get("fields")
    if not (
        isinstance(fields, list)
        and all(
            isinstance(f, dict)
            and {"target", "source", "transform"} <= f.keys()
            and all(isinstance(f[k], str) for k in ("target", "source", "transform"))
            for f in fields
        )
    ):
        raise HTTPException(422, "fields must be a list of {target, source, transform}")
    checks = agent.check_draft(cfg.get("fields", []), vendors.ATS_SAMPLE)
    if cfg.get("name") != "ats" or not all(c["ok"] for c in checks):
        raise HTTPException(409, {"reason": "config does not pass the checks against the vendor sample", "checks": checks})
    ws.add_connector(cfg)
    return {"run": ws.run("ats"), **ws.snapshot()}
