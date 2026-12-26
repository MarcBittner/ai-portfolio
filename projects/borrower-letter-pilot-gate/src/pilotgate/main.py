"""HTTP layer. The server keeps nothing: the page sends the sheet and letters with each request."""
import csv
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from . import clocks, model, playbook, reader, sample
from . import judge as judging

MAX_LETTERS = 200
MAX_BODY = 1_500_000
app = FastAPI(title="Borrower letter pilot gate")

Cue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
Cues = Annotated[list[Cue], Field(max_length=60)]
Definition = Annotated[str, StringConstraints(max_length=600)]
Id = Annotated[str, StringConstraints(min_length=1, max_length=40)]
Route = Literal["error", "info", "hardship", "general"]


class Strict(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)


class Sheet(Strict):
    definitions: dict[Route, Definition]
    cues: dict[Route, Cues]
    unmatched_to_person: bool = False
    two_routes_to_person: bool = False


class Letter(Strict):
    id: Id
    set: Literal["practice", "held", "reserve"]
    received: Annotated[str, StringConstraints(pattern=r"^20\d\d-\d\d-\d\d$")]
    truth: Route
    clock: Literal["", "error", "payoff", "info", "owner", "hardship"]
    text: Annotated[str, StringConstraints(min_length=1, max_length=3000)]
    words: Annotated[str, StringConstraints(max_length=80)] = ""
    why: Annotated[str, StringConstraints(max_length=400)] = ""


class Answer(Strict):
    id: Id
    route: Literal["error", "info", "hardship", "general", "person"]
    quote: Annotated[str, StringConstraints(max_length=3000)] = ""
    note: Annotated[str, StringConstraints(max_length=300)] = ""


Letters = Annotated[list[Letter], Field(min_length=1, max_length=MAX_LETTERS)]


class Inputs(Strict):
    volume: int = Field(ge=1, le=1_000_000)
    share_error: float = Field(ge=0, le=100)
    share_info: float = Field(ge=0, le=100)
    share_hardship: float = Field(ge=0, le=100)
    read_min: float = Field(ge=0, le=240)
    confirm_min: float = Field(ge=0, le=240)
    reroute_min: float = Field(ge=0, le=240)
    rate: float = Field(ge=0, le=1000)
    miss_cost: float = Field(ge=0, le=1_000_000)
    running: float = Field(ge=0, le=1_000_000)
    sample_pct: float = Field(ge=0, le=100)
    tolerance_pct: float = Field(ge=1, le=50)

    @model_validator(mode="after")
    def shares_fit(self):
        if self.share_error + self.share_info + self.share_hardship > 100:
            raise ValueError("The three shares of mail with a clock add up to more than 100%.")
        return self


class ReadIn(Strict):
    sheet: Sheet
    letters: Letters
    reader: Literal["rules", "model", "paste"] = "rules"
    pasted: Annotated[str, StringConstraints(max_length=400_000)] = ""


class JudgeIn(Strict):
    letters: Letters
    answers: Annotated[list[Answer], Field(max_length=MAX_LETTERS)]
    inputs: Inputs


class TeachIn(Strict):
    sheet: Sheet
    letters: Letters
    answers: Annotated[list[Answer], Field(max_length=MAX_LETTERS)]


class PlaybookIn(JudgeIn):
    sheet: Sheet
    by: Annotated[str, StringConstraints(max_length=80)] = "Phrase rules"
    reader: Literal["rules", "model", "paste"] = "rules"


class ParseIn(Strict):
    text: Annotated[str, StringConstraints(max_length=700_000)]
    held_only: bool = False


FIELD_NAMES = {"volume": "Letters a month", "share_error": "Notices of error, % of mail", "share_info": "Information requests, %",
               "share_hardship": "Hardship letters, %", "read_min": "Minutes to sort one by hand",
               "confirm_min": "Minutes to confirm", "reroute_min": "Minutes to re-route", "rate": "Cost of an hour",
               "miss_cost": "Cost of a missed clock", "running": "Monthly running cost", "sample_pct": "Spot check, %",
               "tolerance_pct": "Miss rate you accept, %"}


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    e = exc.errors()[0]
    loc = [str(x) for x in e["loc"] if x != "body"]
    name = next((FIELD_NAMES[x] for x in loc if x in FIELD_NAMES), " ".join(loc))
    said = e["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{name}: {said}" if name and name != "inputs" else said}, 422)


@app.exception_handler(ValueError)
async def bad_value(_: Request, exc: ValueError):
    return JSONResponse({"detail": str(exc)[:300]}, 422)


@app.exception_handler(csv.Error)
async def bad_csv(_: Request, exc: csv.Error):
    return JSONResponse({"detail": "This does not read as CSV. Check that every quotation mark that opens is closed again."}, 422)


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is too much text at once. Keep it under 1.5 MB."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


def plain(items) -> list[dict]:
    return [x.model_dump() for x in items]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    letters = sample.sample_letters()
    return {"sheet": sample.first_sheet(), "letters": letters, "inputs": sample.INPUTS, "model": model.connected()}


@app.post("/api/read")
def read(q: ReadIn):
    sheet, letters = q.sheet.model_dump(), plain(q.letters)
    if len({x["id"] for x in letters}) != len(letters):
        raise ValueError("Two letters have the same id.")
    if q.reader == "model":
        return model.read(sheet, letters)
    if q.reader == "paste":
        answers = reader.check_answers(letters, reader.parse_answers(q.pasted))
        if all(a["note"].startswith("No answer") for a in answers):
            raise ValueError("None of the pasted ids belongs to a letter here.")
        return {"answers": answers, "by": "paste", "label": "Pasted answers", "notice": ""}
    return {"answers": reader.read_by_phrases(sheet, letters), "by": "rules", "label": "Phrase rules", "notice": ""}


@app.post("/api/judge")
def judge(q: JudgeIn):
    return judging.judge(plain(q.letters), plain(q.answers), q.inputs.model_dump())


@app.post("/api/teach")
def teach(q: TeachIn):
    sheet, changes = reader.teach(q.sheet.model_dump(), plain(q.letters), plain(q.answers))
    return {"sheet": sheet, "changes": changes}


@app.post("/api/prompt")
def prompt(q: ReadIn):
    return {"text": reader.prompt(q.sheet.model_dump(), plain(q.letters))}


@app.post("/api/letters")
def letters(q: ParseIn):
    found, problems = sample.parse_letters(q.text, MAX_LETTERS, q.held_only)
    if not found:
        raise ValueError(" ".join(problems[:3]) or "No letters found under the header line.")
    return {"letters": found, "problems": problems}


@app.get("/api/deadlines")
def deadlines(clock: str, received: str):
    return clocks.deadlines(clock, received)


@app.post("/api/playbook")
def make_playbook(q: PlaybookIn):
    ls, an, v = plain(q.letters), plain(q.answers), q.inputs.model_dump()
    return {"text": playbook.build(q.sheet.model_dump(), ls, an, judging.judge(ls, an, v), v, q.by, q.reader)}


@app.api_route("/api/{rest:path}", methods=["GET", "POST"], include_in_schema=False)
def no_such(rest: str):
    return JSONResponse({"detail": "There is nothing at this address."}, 404)


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))


@app.get("/{path:path}", include_in_schema=False)
def page(path: str):
    f = (DIST / path).resolve()
    if path and f.is_relative_to(DIST.resolve()) and f.is_file():
        return FileResponse(f, headers={"cache-control": "public, max-age=31536000, immutable"} if path.startswith("assets/") else {})
    if Path(path).suffix:  # a missing file is not the page, and nobody in between may keep the answer
        return JSONResponse({"detail": "There is no such file."}, 404, headers={"cache-control": "private, no-store"})
    index = DIST / "index.html"
    if not index.is_file():
        return JSONResponse({"detail": "The page is not built. Run npm run build in web."}, 404)
    return FileResponse(index, headers={"cache-control": "no-cache"})
