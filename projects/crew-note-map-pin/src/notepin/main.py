import hashlib
import json
import os
import re
import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import model, trial
from .network import SAMPLE, BadNetwork, Network, sample
from .shapes import Answer, Fix, Reading, Settings, Strict
from .solver import areas, check, decide

MAX_BODY = 1_500_000
app = FastAPI(title="Crew note map pin", docs_url=None, redoc_url=None, openapi_url=None)


class Asked(Strict):
    network: dict | None = None


class ReadAsk(Asked):
    text: str = Field(min_length=1, max_length=600)


class DecideAsk(Asked):
    reading: Reading
    fix: Fix | None = None
    settings: Settings = Settings()
    answers: list[Answer] = Field(default=[], max_length=10)
    dropped: list[int] = Field(default=[], max_length=17)
    areas: bool = False


class Added(Strict):
    id: str = Field(max_length=12)
    text: str = Field(min_length=1, max_length=600)
    fix: Fix | None = None
    meant: str = Field(max_length=60)


class TrialAsk(Strict):
    now: Settings = Settings()
    own: Settings | None = None
    added: list[Added] = Field(default=[], max_length=60)
    target_pct: float = Field(default=5, ge=0.5, le=50)
    ask_limit_pct: float = Field(default=60, ge=0, le=100)
    use_model: bool = False


class Memory:
    """The last few hundred readings. A restart loses nothing: the note is read again."""

    def __init__(self, size: int):
        self.size, self.lock = size, threading.Lock()
        self.kept: OrderedDict = OrderedDict()

    def get(self, key):
        with self.lock:
            if key in self.kept:
                self.kept.move_to_end(key)
            return self.kept.get(key)

    def put(self, key, value):
        with self.lock:
            self.kept[key] = value
            while len(self.kept) > self.size:
                self.kept.popitem(last=False)


one_at_a_time = threading.Lock()
readings, networks = Memory(600), Memory(8)


class Refused(Exception):
    def __init__(self, message: str, status: int = 422):
        self.message, self.status = message, status


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"error": e.message}, e.status)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"][1:])
    return JSONResponse({"error": f"{where or 'Request'}: {first['msg']}"}, 422)


@app.middleware("http")
async def size(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"error": "The request does not say how long it is."}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"error": "That is too large. The limit is 1.5 MB."}, 413)
    return await call_next(request)


def the_map(raw: dict | None) -> tuple[Network, str]:
    if raw is None:
        return sample(), "sample"
    try:
        key = hashlib.sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()
        net = networks.get(key)
        if net is None:
            net = Network(raw)
            networks.put(key, net)
    except BadNetwork as e:
        raise Refused(str(e)) from None
    except (RecursionError, OverflowError):
        raise Refused("This file cannot be read as a map.") from None
    return net, key


def reading_of(net: Network, key: str, text: str) -> Reading:
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f\ud800-\udfff]", " ", text)
    if not text.strip():
        raise Refused("The note is empty.")
    where = (key, text, model.connected())
    found = readings.get(where)
    if found is None:
        found = model.read_note(net, text)
        # A fallback is not kept, so the model gets another chance at the same note later.
        if found.reader == "model" or not model.connected():
            readings.put(where, found)
    return found


@app.get("/health")
def health():
    return {"ok": True, "assets": len(sample().ids), "model": model.connected()}


@app.get("/api/start")
def start():
    return {"network": json.loads(SAMPLE.read_text()), "model": model.connected(),
            "notes": [{k: n[k] for k in ("id", "text", "fix")} for n in trial.notes("sample_notes")],
            "trial_notes": trial.notes("trial_notes"), "settings": Settings().model_dump()}


@app.post("/api/map")
def load_map(ask: Asked):
    net, _ = the_map(ask.network)
    return {"assets": len(net.ids), "roads": len(net.roads), "streams": len(net.waters),
            "off_road": sum(r is None for r in net.road_of)}


@app.post("/api/read")
def read(ask: ReadAsk):
    return reading_of(*the_map(ask.network), ask.text)


@app.post("/api/decide")
def place(ask: DecideAsk):
    net, _ = the_map(ask.network)
    try:
        reading = check(net, ask.reading)
    except ValueError as e:
        raise Refused(str(e)) from None
    out = decide(net, reading, ask.fix, ask.settings, ask.answers, ask.dropped)
    if ask.areas:
        with one_at_a_time:
            out["areas"] = areas(net, reading, ask.fix, ask.settings)
    return out


@app.post("/api/trial")
def try_changes(ask: TrialAsk):
    net = sample()
    if ask.use_model and not model.connected():
        raise Refused("No model is connected here.", 409)
    added = [a.model_dump() for a in ask.added]
    for a in added:
        if a["meant"] not in net.ids:
            raise Refused(f"{a['meant']} is not on the sample map.")
    notes = trial.notes("trial_notes") + added
    if ask.use_model:
        with ThreadPoolExecutor(4) as pool:
            found = list(pool.map(lambda n: reading_of(net, "sample", n["text"]), notes))
    else:
        found = [model.read(net, n["text"]) for n in notes]
    out = trial.compare(net, list(zip(notes, found, strict=True)), ask.now, ask.own, ask.target_pct, ask.ask_limit_pct)
    return out | {"by_model": sum(r.reader == "model" for r in found)}


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
