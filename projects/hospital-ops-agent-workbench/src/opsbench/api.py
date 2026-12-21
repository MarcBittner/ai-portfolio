import re
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import __version__, data, engine, llm
from .evaluate import ab

STATIC = Path(__file__).parent / "static"
LOG_MAX = 200
SYSTEM = ("You write one short, plain sentence for a hospital operations coordinator summarising what the assistant did. "
          "Use only the facts given. No new numbers, names or promises.")


class RunReq(BaseModel):
    text: str = Field(min_length=3, max_length=300)
    version: str = Field(default="v2", pattern="^v[12]$")
    patient: str = Field(default="", max_length=10)


def summary(r: engine.Run, who: str) -> dict:
    steps = "; ".join(f"{t['state']}: {t['note']}" for t in r.trace)
    template = f"{r.outcome.capitalize()}: {steps}."
    res = llm.complete(SYSTEM, f"Outcome {r.outcome}. Steps: {steps}. Actions: {r.actions}", 60, who)
    facts = steps + str(r.actions)
    ok = res.answered and 0 < len(res.text.strip()) < 280 and all(n in facts for n in re.findall(r"\d+", res.text))
    return {"text": res.text.strip() if ok else template, "model": res.to_dict(), "used_model_text": bool(ok)}


def create_app() -> FastAPI:
    app = FastAPI(title="hospital-ops-agent-workbench", version=__version__)
    log: list[dict] = []

    @app.get("/health")
    def health():
        return {"ok": True, "version": __version__, "workflow_errors": engine.validate(engine.WORKFLOWS)}

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/cases")
    def cases():
        return data.CASES

    @app.get("/api/workflows")
    def workflows():
        return {"workflows": engine.WORKFLOWS, "errors": engine.validate(engine.WORKFLOWS)}

    @app.get("/api/doc", response_class=PlainTextResponse)
    def doc():
        return engine.conversation_doc()

    @app.post("/api/run")
    def run(req: RunReq, request: Request):
        r = engine.run(req.text, req.version, req.patient.upper())
        who = (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
               or (request.client.host if request.client else ""))
        out = r.public() | {"summary": summary(r, who)}
        log.append({"text": r.text, "version": r.version, "intent": r.intent, "outcome": r.outcome})
        del log[:-LOG_MAX]
        return out

    @app.get("/api/eval")
    def evaluate():
        return ab()

    @app.get("/api/monitor")
    def monitor():
        n = len(log)
        by = {}
        for e in log:
            by[e["outcome"]] = by.get(e["outcome"], 0) + 1
        return {"runs": n, "by_outcome": by, "fallbacks": [e for e in log if e["outcome"] == "fallback"][-20:]}

    return app


app = create_app()
