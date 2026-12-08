from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from firstline import agent, gateway
from firstline.evaluate import evaluate
from firstline.incidents import BY_ID, INCIDENTS, TEAM_HISTORY

app = FastAPI(title="On-call first responder agent")
PAGE = Path(__file__).parent / "static" / "index.html"


class Run(BaseModel):
    incident: str
    use_model: bool = False
    price_per_mtok: float = Field(3.0, ge=0, le=1000)


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok", "gateway": gateway.configured()}


@app.get("/api/incidents")
def incidents():
    return [{"id": i.id, "team": i.team, "service": i.service, "alert": i.alert} for i in INCIDENTS]


@app.get("/api/trust")
def trust():
    return [agent.trust(t) for t in TEAM_HISTORY]


@app.get("/api/eval")
def eval_report():
    return evaluate()


@app.post("/api/respond")
def respond(body: Run, request: Request):
    inc = BY_ID.get(body.incident)
    if not inc:
        raise HTTPException(404, "unknown incident")
    visitor = request.headers.get("x-forwarded-for", "local").split(",")[0].strip()
    return agent.respond(inc, visitor, body.use_model, body.price_per_mtok)
