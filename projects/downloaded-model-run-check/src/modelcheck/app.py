"""One page, one action. Each visitor's rule, converted copies and record live in memory under a random cookie."""

import hashlib
import secrets
import threading
from collections import OrderedDict
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import check, convert

STATIC = Path(__file__).parent / "static"
BASE_LICENCES = ("apache-2.0", "mit")
MAX_VISITORS = 500
MAX_LINES = 40
COOKIE = "visit"
VISITORS: OrderedDict[str, dict] = OrderedDict()
LOCK = threading.Lock()

app = FastAPI(title="Downloaded model run check")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _new():
    return {"licences": list(BASE_LICENCES), "copies": {}, "audit": []}


def _visitor(request: Request, response: Response):
    key = request.cookies.get(COOKIE, "")
    with LOCK:
        if key not in VISITORS:
            key = secrets.token_urlsafe(16)
            VISITORS[key] = _new()
            while len(VISITORS) > MAX_VISITORS:
                VISITORS.popitem(last=False)
            response.set_cookie(COOKIE, key, httponly=True, samesite="lax")
        VISITORS.move_to_end(key)
        return VISITORS[key]


def _file(visitor, name):
    if name in visitor["copies"]:
        return visitor["copies"][name]
    record = check.catalog().get(name)
    if record is None:
        raise HTTPException(404, "There is no file with that name.")
    return check.sample(name), record


def _log(visitor, event, name, *parts):
    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    visitor["audit"] = [*visitor["audit"], " | ".join([stamp, event, name, *parts])][-MAX_LINES:]


def _run(visitor, name):
    data, record = _file(visitor, name)
    result = check.check(name, data, record, visitor["licences"])
    failed = [c["id"] for c in result["checks"] if not c["ok"]]
    _log(
        visitor,
        result["verdict"].upper(),
        name,
        f"sha256:{result['fingerprint']}",
        f"licences allowed: {', '.join(visitor['licences'])}",
        f"failed: {', '.join(failed)}" if failed else "passed: all 4 checks",
    )
    result["audit"] = visitor["audit"]
    result["copy_of"] = record.get("copy_of")
    return result


class FileChoice(BaseModel):
    file: str = Field(max_length=80)


class Licence(BaseModel):
    licence: str = Field(max_length=40)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state(request: Request):
    visitor = VISITORS.get(request.cookies.get(COOKIE, "")) or _new()
    records = [*check.catalog().values(), *(record for _, record in visitor["copies"].values())]
    return {
        "files": [{k: r[k] for k in ("name", "about", "licence")} for r in records],
        "licences": visitor["licences"],
        "audit": visitor["audit"],
    }


@app.post("/api/check")
def run_check(choice: FileChoice, request: Request, response: Response):
    return _run(_visitor(request, response), choice.file)


@app.post("/api/convert")
def run_convert(choice: FileChoice, request: Request, response: Response):
    visitor = _visitor(request, response)
    data, record = _file(visitor, choice.file)
    result = check.check(choice.file, data, record, visitor["licences"])
    if not result["can_convert"]:
        raise HTTPException(409, f"Not converted: {result['convert_blocked']}.")
    try:
        copy = convert.to_safetensors(data)
    except convert.Refused as e:
        raise HTTPException(409, f"Not converted: {e}.") from e
    name = Path(choice.file).stem + ".safetensors"
    fingerprint = hashlib.sha256(copy).hexdigest()
    # The copy's fingerprint is made here; the line in the record ties it to the file the publisher released.
    visitor["copies"][name] = (copy, dict(record, name=name, sha256=fingerprint, copy_of=choice.file))
    source = f"from sha256:{record['sha256']}"
    _log(visitor, "CONVERTED", f"{choice.file} -> {name}", source, f"to sha256:{fingerprint}")
    return _run(visitor, name)


@app.post("/api/allow")
def allow(body: Licence, request: Request, response: Response):
    if body.licence not in {r["licence"] for r in check.catalog().values()}:
        raise HTTPException(422, "No sample file has that licence.")
    visitor = _visitor(request, response)
    if body.licence not in visitor["licences"]:
        visitor["licences"] = [*visitor["licences"], body.licence]
        _log(visitor, "RULE CHANGED", "licence list", f"added {body.licence}")
    return {"licences": visitor["licences"], "audit": visitor["audit"]}


@app.post("/api/reset")
def reset(request: Request, response: Response):
    with LOCK:
        VISITORS.pop(request.cookies.get(COOKIE, ""), None)
    response.delete_cookie(COOKIE)
    return {"status": "reset"}
