import secrets
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from index_chat import backtest
from index_chat.agent import converse
from index_chat.data import BY_SYM, MONTHS
from index_chat.methodology import Methodology, diff, rulebook, select

MAX_SESSIONS = 500
MAX_VERSIONS = 30
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()
BENCH = backtest.benchmark()

app = FastAPI(title="index-methodology-chat")
_sessions: "OrderedDict[str, list[dict]]" = OrderedDict()
_lock = threading.Lock()


class Message(BaseModel):
    text: str = Field(max_length=600)


class Revert(BaseModel):
    version: int


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def make_version(n: int, m: Methodology, prev: Methodology | None, request: str, source: dict,
                 reply: str = "", rejected: list[str] | None = None) -> dict:
    bt = backtest.run(m)
    holdings = select(m, MONTHS - 1)
    return {
        "v": n, "methodology": m.to_dict(), "fingerprint": m.fingerprint(), "diff": diff(prev, m),
        "request": request, "source": source, "reply": reply, "rejected": rejected or [],
        "metrics": bt["metrics"], "series": bt["series"], "labels": bt["labels"],
        "rulebook": rulebook(m),
        "holdings": [{"sym": h.sym, "name": BY_SYM[h.sym].name, "does": BY_SYM[h.sym].does,
                      "theme": BY_SYM[h.sym].theme, "weight_pct": round(h.weight * 100, 1),
                      "why": h.why} for h in holdings],
    }


def view(sid: str, versions: list[dict], last: dict | None = None) -> dict:
    return {"id": sid, "versions": versions, "benchmark": BENCH, "last": last}


def _get(sid: str) -> list[dict]:
    with _lock:
        v = _sessions.get(sid)
        if v is None:
            raise HTTPException(404, "This session expired. Start again.")
        _sessions.move_to_end(sid)
        return v


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return PAGE


@app.post("/api/sessions")
def start(msg: Message, req: Request) -> dict:
    out = converse(msg.text, Methodology(), first=True, visitor=_visitor(req))
    last = {"status": out.status, "reason": out.reason, "rejected": out.rejected, "source": out.source}
    if out.status != "ok":
        return view("", [], last)
    sid = secrets.token_hex(8)
    versions = [make_version(1, out.methodology, None, msg.text, out.source, out.reply, out.rejected)]
    with _lock:
        _sessions[sid] = versions
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    return view(sid, versions, last)


@app.post("/api/sessions/{sid}/messages")
def message(sid: str, msg: Message, req: Request) -> dict:
    versions = _get(sid)
    cur = Methodology(**{k: tuple(v) if isinstance(v, list) else v
                         for k, v in versions[-1]["methodology"].items()})
    out = converse(msg.text, cur, first=False, visitor=_visitor(req))
    last = {"status": out.status, "reason": out.reason, "rejected": out.rejected, "source": out.source}
    if out.status == "ok":
        if len(versions) >= MAX_VERSIONS:
            raise HTTPException(409, f"A session keeps at most {MAX_VERSIONS} versions. Start a new one.")
        versions.append(make_version(len(versions) + 1, out.methodology, cur, msg.text, out.source,
                                     out.reply, out.rejected))
    return view(sid, versions, last)


@app.post("/api/sessions/{sid}/revert")
def revert(sid: str, body: Revert) -> dict:
    versions = _get(sid)
    if not 1 <= body.version <= len(versions):
        raise HTTPException(400, "No such version.")
    if len(versions) >= MAX_VERSIONS:
        raise HTTPException(409, f"A session keeps at most {MAX_VERSIONS} versions. Start a new one.")
    target = versions[body.version - 1]["methodology"]
    m = Methodology(**{k: tuple(v) if isinstance(v, list) else v for k, v in target.items()})
    cur = Methodology(**{k: tuple(v) if isinstance(v, list) else v
                         for k, v in versions[-1]["methodology"].items()})
    versions.append(make_version(len(versions) + 1, m, cur, f"restore version {body.version}",
                                 {"kind": "rules", "label": "restored by you; history kept"}))
    return view(sid, versions, {"status": "ok", "reason": "", "rejected": [], "source": versions[-1]["source"]})


@app.get("/api/sessions/{sid}")
def get(sid: str) -> dict:
    return view(sid, _get(sid))
