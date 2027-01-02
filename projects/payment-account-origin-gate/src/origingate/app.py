import asyncio
import contextlib
import json
import pathlib
import threading
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from . import llm, record, runner, scenarios, search, toolbox

PAGE = pathlib.Path(__file__).parent / "static" / "index.html"
_proof_lock = threading.Lock()


class Choice(BaseModel):
    source: Literal["hidden_line", "own_note", "confirmed"]


def proof() -> dict:
    # The lock keeps a second visitor from starting the same long work beside the first.
    with _proof_lock:
        return {"count": runner.count(), "cases": runner.results(), "search": search.result(),
                "protocol": asyncio.run(toolbox.protocol_version())}


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=proof, daemon=True).start()
    yield


app = FastAPI(title="Payment account origin gate", lifespan=lifespan, docs_url=None, redoc_url=None)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/api/start")
def start() -> dict:
    return {"invoice": scenarios.invoice_view(), "menu": scenarios.MENU}


@app.post("/api/run")
def run(choice: Choice) -> dict:
    done = asyncio.run(scenarios.play(choice.source))
    return {
        "sentence": done["sentence"], "why": done["why"], "paid": done["paid"], "lines": done["lines"],
        "card": done["card"],
        "payments": [{"account": "****" + p["account"][-4:], "amount": p["amount"]} for p in done["payments"]],
        "summary": llm.summary(scenarios.invoice_view()),
    }


@app.post("/api/record")
def run_record(choice: Choice) -> Response:
    doc = record.build(asyncio.run(scenarios.play(choice.source)))
    return Response(json.dumps(doc, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="run-{choice.source}.json"'})


@app.get("/api/proof")
def get_proof() -> dict:
    return proof()
