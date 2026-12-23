from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from .store import Refused, Store

app = FastAPI(title="Certified data cutover")
store = Store()
INDEX = Path(__file__).parent / "static" / "index.html"


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(KeyError)
def missing(_: Request, exc: KeyError):
    return JSONResponse({"detail": "Not found"}, status_code=404)


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    return store.state()


@app.post("/api/reset")
def reset():
    store.reset()
    return store.state()


@app.post("/api/reports/{rid}/parity")
def parity(rid: str):
    return store.parity(rid)


@app.post("/api/reports/{rid}/certify")
def certify(rid: str):
    store.certify(rid)
    return store.state()


@app.post("/api/reports/{rid}/retire")
def retire(rid: str):
    store.retire(rid)
    return store.state()


@app.post("/api/pairs/{pair_id}/{decision}")
def decide(pair_id: int, decision: Literal["merge", "separate"]):
    store.decide(pair_id, decision)
    return store.state()


@app.post("/api/wear/dedupe")
def dedupe():
    return {"removed": store.fix_wear()}


@app.post("/api/submission/fix")
def fix():
    store.apply_fixes()
    return store.state()


@app.post("/api/submission/publish")
def publish():
    store.publish()
    return store.state()
