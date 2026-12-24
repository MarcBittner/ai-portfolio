import os
import re
from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agents, assess, llm, tco
from .data import ACCOUNTS

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="AI deal architecture desk", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=WEB), name="static")


def _sid(value: str) -> str:
    return value if re.fullmatch(r"[A-Za-z0-9-]{8,64}", value or "") else "anonymous"


class Notes(BaseModel):
    notes: str = Field(max_length=6000)


class Call(BaseModel):
    agent: str
    tool: str
    target: str = Field("", max_length=80)
    eu_only: bool = True


class Approval(BaseModel):
    id: str
    approver: str = Field(min_length=2, max_length=60)
    ok: bool


class Brief(Notes):
    account: str = Field("", max_length=120)
    money: tco.Inputs = tco.Inputs()


@app.get("/health")
def health():
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/setup")
def setup():
    return {"accounts": ACCOUNTS, "agents": agents.AGENTS, "tools": agents.TOOLS}


@app.post("/api/assess")
def run_assess(body: Notes):
    out = assess.assess(body.notes)
    out["architecture"] = assess.architecture({r["key"] for r in out["rows"]})
    return out


@app.post("/api/model-read")
def run_model(body: Notes, x_session: str = Header("")):
    return assess.model_read(body.notes, visitor=_sid(x_session))


@app.post("/api/agent/call")
def agent_call(body: Call, x_session: str = Header("")):
    if body.agent not in agents.AGENTS or body.tool not in agents.TOOLS:
        raise HTTPException(422, "unknown agent or tool")
    return agents.call(_sid(x_session), body.agent, body.tool, body.target, body.eu_only)


@app.post("/api/agent/approve")
def agent_approve(body: Approval, x_session: str = Header("")):
    out = agents.approve(_sid(x_session), body.id, body.approver, body.ok)
    if out is None:
        raise HTTPException(409, "nothing is waiting under that number")
    return out


@app.get("/api/agent/log")
def agent_log(response: Response, x_session: str = Header("")):
    response.headers["Cache-Control"] = "private, no-store"
    return agents.view(_sid(x_session))


@app.post("/api/agent/reset")
def agent_reset(x_session: str = Header("")):
    agents.reset(_sid(x_session))
    return {"ok": True}


@app.post("/mcp")
def mcp(msg: Annotated[dict, Body()], x_agent: str = Header("research"), x_session: str = Header("")):
    out = agents.rpc(_sid(x_session), x_agent, msg)
    return Response(status_code=202) if out is None else out


@app.post("/api/tco")
def run_tco(body: tco.Inputs):
    return tco.compare(body)


@app.post("/api/brief")
def brief(body: Brief):
    a = assess.assess(body.notes)
    arch = assess.architecture({r["key"] for r in a["rows"]})
    money = tco.compare(body.money)
    names = dict(arch["nodes"])
    lines = [f"# Solution architecture brief: {body.account or 'account'}", "", a["verdict"], "", "## Risk register", ""]
    lines += [
        f"- **{r['requirement']}** ({r['severity']}, {r['verdict']}). Asked by {', '.join(r['asked_by'])}. {r['answer']}"
        for r in a["rows"]
    ]
    lines += ["", "## Validation plan", ""]
    lines += [f"{n}. {r['requirement']}: {r['test']}" for n, r in enumerate(a["rows"], 1)]
    lines += ["", "## Reference architecture", ""]
    lines += [f"- {names[x]} to {names[y]}: {how}" for x, y, how in arch["edges"]]
    lines += [f"- {b}" for b in arch["boundary"]]
    lines += ["", "## Build or buy, three years", ""]
    for k in ("buy", "build"):
        o = money["options"][k]
        lines.append(f"- {k.title()}: cost ${o['cost']:,}, value ${o['value']:,}, net ${o['net']:,}")
    lines.append(f"- On these assumptions: {money['recommend']}.")
    lines += ["", "## Not yet discussed", ""] + [f"- {x}" for x in a["not_discussed"]]
    return PlainTextResponse(
        "\n".join(lines) + "\n",
        headers={"Content-Disposition": 'attachment; filename="architecture-brief.md"', "Cache-Control": "private, no-store"},
    )
