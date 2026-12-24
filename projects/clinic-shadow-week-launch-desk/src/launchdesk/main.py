"""HTTP layer. It keeps nothing: the browser sends the week and the answers with each request."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import message, sample
from .replay import Answer, Calendar, DataError, Settings, Week, board, read_week

app = FastAPI(title="Clinic shadow week launch desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MOST_BYTES = 3_000_000  # the largest week the fields below allow, with room for JSON


class WeekText(BaseModel):
    rules: str = Field(max_length=200_000)
    words: str = Field(max_length=200_000)
    calls: str = Field(max_length=600_000)
    phrases: str = Field(max_length=10_000)


class Board(BaseModel):
    week: WeekText
    settings: Settings
    answers: dict[str, Answer] = Field(default={}, max_length=200)

    def read(self) -> Week:
        if self.settings.go_live <= self.settings.today:
            raise DataError("The go-live day must be after today.")
        if not Calendar(self.settings.holidays).works(self.settings.go_live):
            raise DataError(f"{self.settings.go_live} is not a working day. Choose a weekday that is not a holiday.")
        return read_week(self.week.rules, self.week.words, self.week.calls, self.week.phrases.splitlines())


class Message(Board):
    clinic: str


@app.middleware("http")
async def size_limit(request: Request, call_next):
    """A body is held in memory, so its size is checked before it is read."""
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": "The request has to say how long it is."}, 411)
        if int(length) > MOST_BYTES:
            return JSONResponse({"detail": "This week is too large. The desk takes up to 2,000 calls."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def plain_error(_, e: RequestValidationError) -> JSONResponse:
    where = [str(x) for x in e.errors()[0]["loc"]]
    text = {"today": "Give today as a full date.", "go_live": "Give the go-live day as a full date.",
            "holidays": "Write each holiday as 2027-05-31, with commas between them.", "calls": "The calls are longer than 600,000 characters.",
            "rules": "The rule sheet is longer than 200,000 characters.", "words": "The word list is longer than 200,000 characters.",
            "phrases": "The nurse line phrases are longer than 10,000 characters."}
    detail = next((text[w] for w in where if w in text), "A limit is outside its range." if "limits" in where else "This request is not complete.")
    return JSONResponse({"detail": detail}, 422)


@app.exception_handler(DataError)
async def data_error(_, e: DataError) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    week = {"rules": sample.RULES, "words": sample.WORDS, "calls": sample.CALLS, "phrases": sample.PHRASES}
    return {"week": week, "settings": sample.SETTINGS, "board": board(sample.sample_week(), {}, sample.SETTINGS),
            "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/board")
def get_board(b: Board) -> dict:
    return board(b.read(), b.answers, b.settings)


@app.post("/api/message")
def get_message(m: Message) -> dict:
    week = m.read()
    clinic = next((c for c in board(week, m.answers, m.settings)["clinics"] if c["clinic"] == m.clinic), None)
    if not clinic:
        raise DataError("This clinic is not in the shadow week.")
    days = [c.day.isoformat() for c in week.calls]
    return message.write(clinic, (min(days), max(days)))


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
