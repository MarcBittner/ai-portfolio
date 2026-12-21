from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .engine import Board

app = FastAPI(title="Security agent-gated program board")
board = Board()
STATIC = Path(__file__).parent / "static"


class Decision(BaseModel):
    approve: bool


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return board.snapshot()


@app.post("/api/triage")
def triage():
    return {"triaged": board.run_agents()}


@app.post("/api/findings/{fid}/decision")
def decision(fid: str, d: Decision):
    try:
        return board.decide(fid, d.approve)
    except KeyError:
        raise HTTPException(404, "unknown finding") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/findings/{fid}/merge")
def merge(fid: str):
    try:
        board.merge_without_approval(fid)
    except KeyError:
        raise HTTPException(404, "unknown finding") from None
    except PermissionError as e:
        raise HTTPException(403, str(e)) from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/reset")
def reset():
    board.reset()
    return {"ok": True}
