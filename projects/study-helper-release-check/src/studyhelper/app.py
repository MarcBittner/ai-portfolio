from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import answer, board

STATIC = Path(__file__).parent / "static"
MAX_QUESTION = 400

app = FastAPI(title="Study helper release check", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str | None = None
    text: str | None = Field(None, max_length=MAX_QUESTION)
    limits: board.Limits = board.Limits()

    @model_validator(mode="after")
    def one_question(self):
        if self.question_id is not None:
            if self.question_id not in answer.LEARNER or self.text:
                raise ValueError("pick one of the six questions or write one")
        elif not (self.text or "").strip():
            raise ValueError("write a question")
        return self


@app.exception_handler(RequestValidationError)
async def refused(request: Request, error: RequestValidationError):
    # The default reply repeats what was sent, which could be patient data.
    return JSONResponse({"detail": "That request was not accepted. Check the question and the limits."}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    return {
        "questions": [{"id": i, "question": q} for i, q in answer.LEARNER.items()],
        "limits": board.Limits().model_dump(),
        "max_question": MAX_QUESTION,
    }


@app.post("/api/ask")
def ask(body: Ask):
    result = answer.ask(question_id=body.question_id, text=body.text)
    return {"result": result, "board": board.run(body.limits)}


@app.post("/api/board")
def decide(limits: board.Limits):
    return board.run(limits)
