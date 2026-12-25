from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import board, note
from .board import BadTable, State

app = FastAPI(title="Home care model switch")
MAX_BODY = 4_000_000
# the page's own labels, so that a refused setting can be found again
LABELS = {"hours": "Nurse hours", "read_minutes": "Minutes per read", "margin": "Largest allowed drop in usable output",
          "fix_minutes": "Minutes to fix a small error", "nurse_rate": "Cost of a nurse hour",
          "limit": "Critical errors allowed in 100", "max_seconds": "Slowest 5 in 100 may take, seconds",
          "by_hand_minutes": "Minutes for a nurse to do it by hand", "csv": "Your table"}


@app.middleware("http")
async def guard(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"detail": "That is too much text for this page. Paste fewer cases."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(BadTable)
async def bad_table(_: Request, e: BadTable) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def bad_input(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = " ".join(LABELS.get(str(x), str(x)) for x in first["loc"] if x not in ("body", "settings", "tasks"))
    what = first["msg"].replace("Input should be", "must be").replace("String should have", "must have")
    return JSONResponse({"detail": f"{where or 'Request'}: {what}. Nothing was changed."}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/board")
def get_board(state: State) -> dict:
    return board.build(state)


@app.post("/api/cases")
def get_cases(state: State, group: str) -> dict:
    try:
        return board.look(state, group)
    except KeyError:
        raise HTTPException(404, "That patient group is not in the table") from None


@app.post("/api/note")
def get_note(state: State) -> dict:
    return note.write(board.build(state))


@app.get("/api/format", response_class=PlainTextResponse)
def get_format() -> str:
    return board.template()


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")
