import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .fortios import ConfigError
from .incident import Incident, SheetError, answer, load_sheet

HERE = Path(__file__).parent
SAMPLE_CONFIG = (HERE / "sample" / "firewall.conf").read_text()
SAMPLE_SHEET = (HERE / "sample" / "plant.yaml").read_text()
SAMPLE_INCIDENT = {"states": {"office-pcs": "suspected"}, "staff": 2, "clean_hours": 30}
MAX_BODY = 1_500_000

app = FastAPI(title="Plant cutoff decision desk", docs_url=None, redoc_url=None)
# Two answers at a time keep a small machine able to answer /health.
_slots = threading.BoundedSemaphore(2)


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: str = Field(max_length=1_000_000)
    sheet: str = Field(max_length=60_000)
    incident: Incident = Incident()


def fault(status: int, text: str) -> JSONResponse:
    return JSONResponse({"error": text}, status_code=status)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return fault(411, "The request has no length.")
        if int(length) > MAX_BODY:
            return fault(413, "That is too much text. The config may have one million characters.")
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-cache" if request.method == "GET" else "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(x) for x in first["loc"] if x not in ("body", "incident"))
    return fault(422, f"{where}: {first['msg']}" if where else first["msg"])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"config": SAMPLE_CONFIG, "sheet": SAMPLE_SHEET, "incident": SAMPLE_INCIDENT}


@app.post("/api/answer")
def post_answer(ask: Ask):
    try:
        sheet = load_sheet(ask.sheet)
        with _slots:
            result = answer(ask.config, sheet, ask.incident)
    except SheetError as e:
        return fault(422, str(e))
    except ConfigError as e:
        return fault(422, f"Firewall config: {e}")
    return result | {"systems": [s.model_dump() for s in sheet.systems], "clean_hours": ask.incident.clean_hours}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/", StaticFiles(directory=HERE / "static"), name="static")
