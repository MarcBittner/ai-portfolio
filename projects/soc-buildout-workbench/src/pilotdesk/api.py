from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from pilotdesk import __version__, engine, evaluate

HERE = Path(__file__).parent
app = FastAPI(title="soc-buildout-workbench", version=__version__)
_eval: dict = {}


class OnboardIn(BaseModel):
    source: str
    use_model: bool = True
    wrong: bool = False


class DraftIn(BaseModel):
    report: str | None = None
    text: str = Field("", max_length=500)
    use_model: bool = True


class RuleIn(BaseModel):
    rule: dict
    technique: str
    report: str = ""
    replay: str = "train"


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def _sid(request: Request) -> str:
    return request.headers.get("x-session", "")


def _ok(res: dict, code: int = 422) -> dict:
    if "error" in res and "needs" not in res and "scorecard" not in res:
        raise HTTPException(code, res)
    return res


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/overview")
def overview() -> dict:
    return engine.overview()


@app.get("/api/status")
def status(request: Request) -> dict:
    return engine.status(_sid(request))


@app.post("/api/onboard")
def onboard(body: OnboardIn, request: Request) -> dict:
    if body.source not in engine.REQUIRED:
        raise HTTPException(422, {"error": "unknown source"})
    if body.wrong:
        return engine.bad_mapping(_sid(request), body.source)
    return engine.onboard(_sid(request), body.source, body.use_model, _visitor(request))


@app.post("/api/draft")
def draft(body: DraftIn, request: Request) -> dict:
    return engine.draft(_sid(request), body.report, body.text, body.use_model, _visitor(request))


@app.post("/api/backtest")
def backtest(body: RuleIn, request: Request) -> dict:
    return _ok(engine.backtest(_sid(request), body.rule, body.technique, body.replay))


@app.post("/api/tune")
def tune(body: RuleIn, request: Request) -> dict:
    return _ok(engine.do_tune(_sid(request), body.rule, body.technique))


@app.post("/api/scorecard")
def scorecard(body: RuleIn, request: Request) -> dict:
    return _ok(engine.scorecard(_sid(request), body.rule, body.technique))


@app.post("/api/pr")
def pr(body: RuleIn, request: Request) -> dict:
    return engine.pr(_sid(request), body.rule, body.technique, body.report)


@app.get("/api/eval")
def eval_report() -> dict:
    if not _eval:
        _eval.update(evaluate.run())
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
