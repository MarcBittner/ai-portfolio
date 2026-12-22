from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import changes
from .estate import SERVICES, SUBNETS

app = FastAPI(title="Azure private path troubleshooter")
_PAGE = Path(__file__).parent / "static" / "index.html"


def _known(ticket_id, fix_id=None):
    t = changes.TICKETS.get(ticket_id)
    if t is None or (fix_id is not None and fix_id not in t["fixes"]):
        raise HTTPException(404, "unknown ticket or fix")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(_PAGE)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/tickets")
def tickets():
    return [{"id": k, "title": t["title"], "report": t["report"],
             "from": SUBNETS[t["source"]]["label"], "to": f"{SERVICES[t['service']]['label']} ({t['service']})",
             "fixes": [{"id": f, "label": v["label"]} for f, v in t["fixes"].items()]}
            for k, t in changes.TICKETS.items()]


@app.get("/api/tickets/{ticket_id}/trace")
def trace(ticket_id: str):
    _known(ticket_id)
    return changes.diagnose(ticket_id)


@app.get("/api/tickets/{ticket_id}/fixes/{fix_id}")
def review(ticket_id: str, fix_id: str):
    _known(ticket_id, fix_id)
    return changes.review(ticket_id, fix_id)


@app.get("/api/tickets/{ticket_id}/fixes/{fix_id}/change-request")
def change_request(ticket_id: str, fix_id: str):
    _known(ticket_id, fix_id)
    text = changes.change_request(ticket_id, fix_id)
    if text is None:
        raise HTTPException(409, "the gate refused this fix")
    return {"markdown": text}
