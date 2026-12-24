"""HTTP layer. Each request carries its whole workspace, so nothing a visitor sends is kept here."""
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import answer as answers
from .desk import Desk, sample
from .index import TooManyPieces, holds
from .labels import KNOB, OPTION
from .models import Settings, Workspace
from .note import note

MAX_BODY = 600_000

app = FastAPI(title="RAG pilot go-live desk", docs_url=None, redoc_url=None)
# A plan is seconds of pure computing. One plan and one run at a time keep memory within the container.
planning = threading.Lock()
running = threading.Lock()
SETTINGS = {"days_left": "Working days left", "cost_ceiling": "Prompt cost ceiling", "filter_rule": "Filter rule",
            "questions_per_month": "Questions a month", "price_per_million": "Dollars per million prompt tokens",
            "name": "Name of the pilot", "effort": "Work", "people": "people"}
WRONG = {"greater_than_equal": "must be {ge:g} or more", "less_than_equal": "must be {le:g} or less",
         "string_too_short": "must not be empty", "string_too_long": "may have at most {max_length} characters",
         "too_short": "must have at least {min_length}", "too_long": "may have at most {max_length}",
         "int_from_float": "must be a whole number", "int_parsing": "must be a number", "int_type": "must be a number",
         "float_parsing": "must be a number", "float_type": "must be a number", "missing": "is missing",
         "model_attributes_type": "is not in the form this desk saves", "model_type": "is not in the form this desk saves",
         "dict_type": "is not in the form this desk saves", "list_type": "must be a list"}


class PlanRequest(BaseModel):
    workspace: Workspace


class RunRequest(PlanRequest):
    trial: Settings


class AnswerRequest(RunRequest):
    question: str


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the length of the request."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is more text than this desk takes."}, 413)
    response = await call_next(request)
    response.headers["cache-control"] = "private, no-store" if request.url.path.startswith("/api/") else "no-cache"
    response.headers["x-content-type-options"] = "nosniff"
    response.headers["content-security-policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    return response


def place_on_screen(path: list) -> str:
    """The field a reader sees: ("questions", 2, "text") is "Question 3: text"."""
    if not path:
        return "The pilot"
    if path[0] == "effort" and len(path) == 3 and path[2] in OPTION.get(path[1], {}):
        return f"Work for {KNOB[path[1]]}, {OPTION[path[1]][path[2]]}"
    if len(path) > 2 and isinstance(path[1], int):
        return f"{path[0].removesuffix('s').capitalize()} {path[1] + 1}: {str(path[2]).replace('_', ' ')}"
    return SETTINGS.get(path[0], str(path[0]).replace("_", " ").capitalize())


@app.exception_handler(TooManyPieces)
async def too_many_pieces(request: Request, error: TooManyPieces):
    return JSONResponse({"detail": str(error)}, 422)


@app.exception_handler(RequestValidationError)
async def say_what_is_wrong(request: Request, error: RequestValidationError):
    first = error.errors()[0]
    path = [p for p in first["loc"] if p not in ("body", "workspace")]
    if first["type"] in WRONG:
        return JSONResponse({"detail": f"{place_on_screen(path)} {WRONG[first['type']].format(**first.get('ctx', {}))}."}, 422)
    place = " ".join(str(p) if isinstance(p, str) else f"number {p + 1}" for p in first["loc"]
                     if p not in ("body", "workspace"))
    message = first["msg"].removeprefix("Value error, ")
    if first["type"] == "json_invalid":
        place, message = "", "The request is not valid JSON."
    return JSONResponse({"detail": f"{place}: {message}" if place else message}, 422)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return sample().model_dump()


@app.get("/api/labels")
def get_labels() -> dict:
    return {"knob": KNOB, "option": OPTION}


@app.post("/api/open")
def post_open(r: PlanRequest) -> dict:
    """A pilot file, checked and with its optional parts filled in."""
    return r.workspace.model_dump()


@app.post("/api/run")
def post_run(r: RunRequest) -> dict:
    with running:
        return Desk(r.workspace).run(r.trial.model_dump())


@app.post("/api/plan")
def post_plan(r: PlanRequest) -> dict:
    with planning:
        return Desk(r.workspace).plan()


@app.post("/api/note")
def post_note(r: RunRequest) -> dict:
    with running:
        return {"text": note(Desk(r.workspace), r.trial.model_dump())}


@app.post("/api/answer")
def post_answer(r: AnswerRequest, request: Request) -> dict:
    desk = Desk(r.workspace)
    question = next((q for q in r.workspace.questions if q.id == r.question), None)
    if question is None:
        raise HTTPException(404, f"There is no question {r.question}.")
    with running:
        t = desk.trace(question, r.trial.model_dump())
    if t.leaked:
        names = ", ".join(desk.docs[d].title for d in t.leaked)
        raise HTTPException(409, f"Not sent. The prompt holds text from {names}, which {question.team} may not read.")
    if t.declined:
        return {"text": "I cannot answer that from the documents you may read.", "passages": [], "source": "declined",
                "label": "Declined by rule, no model called", "checked": "The best passage covers too little of the question.",
                "facts": []}
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    reply = answers.answer(question.text, t.prompt, visitor)
    facts = question.facts if question.expect == "answer" else []
    return {**reply, "facts": [{"fact": f, "said": holds(reply["text"], f)} for f in facts]}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))
