import re
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import board, chores, model, sample

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Follow-through desk", docs_url=None, redoc_url=None, openapi_url=None)


class Edit(BaseModel):
    owner: str | None = Field(None, max_length=40)
    due: str | None = Field(None, max_length=10)
    done: bool = False

    @field_validator("due")
    @classmethod
    def real_date(cls, v):
        if v:
            date.fromisoformat(v)
        return v


class PlanIn(BaseModel):
    note: str = Field(max_length=4000)
    note_date: date = Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))
    team: list[str] = Field(default_factory=lambda: list(sample.TEAM), max_length=12)
    edits: dict[str, Edit] = Field(default_factory=dict, max_length=200)
    approved: dict[str, str] = Field(default_factory=dict, max_length=20)

    @field_validator("team")
    @classmethod
    def names(cls, v):
        return [n for n in dict.fromkeys(x.strip() for x in v) if re.fullmatch(r"[^\W\d_][\w'-]{0,30}", n)]

    def run(self) -> dict:
        edits = {k: e.model_dump(exclude_unset=True, exclude_none=True) for k, e in self.edits.items()}
        return board.plan(self.note, self.note_date, self.team, edits, self.approved)


class Chore(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    per_week: float = Field(ge=0, le=1000)
    minutes: float = Field(ge=0, le=2400)
    build_hours: float = Field(ge=0, le=2000)
    needs_check: bool = False


class ChoresIn(BaseModel):
    chores: list[Chore] = Field(max_length=30)


@app.exception_handler(RequestValidationError)
async def bad_input(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = ".".join(str(p) for p in first["loc"][1:]) or "body"
    return JSONResponse({"error": f"{field}: {first['msg']}"}, status_code=422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return {"note": sample.NOTE, "note_date": sample.NOTE_DATE, "team": sample.TEAM, "chores": sample.CHORES}


@app.post("/api/plan")
def post_plan(body: PlanIn):
    return body.run()


@app.post("/api/export.csv")
def post_csv(body: PlanIn):
    return PlainTextResponse(board.to_csv(body.run()), media_type="text/csv")


@app.post("/api/export.json")
def post_hook(body: PlanIn):
    return board.to_hook(body.run())


@app.post("/api/chores")
def post_chores(body: ChoresIn):
    return {"chores": chores.rank([c.model_dump() for c in body.chores]), "check_share": chores.CHECK_SHARE}


@app.post("/api/model")
def post_model(body: PlanIn, request: Request):
    reply, problem = model.ask(body.note, request.headers.get("x-forwarded-for", "")[:60])
    if problem:
        return {"ok": False, "why": problem, "kept": [], "refused": []}
    return model.check(reply, body.note, [i["source"] for i in body.run()["items"]])


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
