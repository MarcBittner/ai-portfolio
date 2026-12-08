from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from driftdesk import fix, gateway, program, redact, rules
from driftdesk.evaluate import evaluate
from driftdesk.samples import SAMPLES

app = FastAPI(title="Paved path drift desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Files(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    live: str = Field(default="", max_length=8000)


class FixAsk(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    finding_id: str = Field(max_length=300)
    use_model: bool = False


class MemoAsk(BaseModel):
    use_model: bool = False


def _visitor(request):
    return request.headers.get("x-forwarded-for", "local").split(",")[0].strip()


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok", "gateway": gateway.configured()}


@app.get("/api/samples")
def samples():
    return {"samples": SAMPLES}


@app.post("/api/scan")
def scan(body: Files):
    try:
        out = rules.scan(body.text, body.live)
    except (ValueError, RecursionError) as e:
        raise HTTPException(422, f"could not read the file: {e}") from e
    return {**out, "secrets_masked": len(redact.secrets_in(body.text + "\n" + body.live))}


@app.post("/api/fix")
def propose(body: FixAsk, request: Request):
    try:
        return fix.propose(body.text, body.finding_id, body.use_model, _visitor(request))
    except KeyError as e:
        raise HTTPException(404, "that finding is not in this file") from e
    except (ValueError, RecursionError) as e:
        raise HTTPException(422, f"could not read the file: {e}") from e


@app.get("/api/program")
def program_view():
    return program.summary()


@app.post("/api/memo")
def memo(body: MemoAsk, request: Request):
    return program.memo(body.use_model, _visitor(request))


@app.get("/api/eval")
def eval_report():
    return evaluate()
