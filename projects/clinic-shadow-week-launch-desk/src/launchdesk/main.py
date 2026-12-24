"""HTTP layer. It keeps nothing: the browser sends the week and the answers with each request."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import message, sample
from .replay import Answer, DataError, Settings, Week, board, read_week

app = FastAPI(title="Clinic shadow week launch desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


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
        return read_week(self.week.rules, self.week.words, self.week.calls, self.week.phrases.splitlines())


class Message(Board):
    clinic: str


@app.exception_handler(RequestValidationError)
async def plain_error(_, e: RequestValidationError) -> JSONResponse:
    where = [str(x) for x in e.errors()[0]["loc"]]
    text = {"today": "Give today as a full date.", "go_live": "Give the go-live day as a full date.",
            "holidays": "Write each holiday as 2027-05-31, with commas between them.", "calls": "The calls are longer than 600,000 characters."}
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
