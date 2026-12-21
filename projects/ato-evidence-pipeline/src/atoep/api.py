import csv
import io
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from atoep import draft, engine, gateway
from atoep.library import SNAPSHOTS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ATO evidence pipeline")
JOBS: dict[str, dict] = {}


class RunReq(BaseModel):
    snapshot: str


def _run(rid: str) -> dict:
    r = engine.RUNS.get(rid)
    if not r:
        raise HTTPException(404, "unknown run")
    return r


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/snapshots")
def snapshots():
    return [{"id": k, "label": v["label"], "blurb": v["blurb"]} for k, v in SNAPSHOTS.items()]


@app.post("/api/run")
def run(req: RunReq):
    if req.snapshot not in SNAPSHOTS:
        raise HTTPException(422, "unknown snapshot")
    r = engine.new_run(req.snapshot)
    return {**r, "log": engine.gate_log(r)}


@app.get("/api/run/{rid}/ssp")
def ssp(rid: str):
    r = _run(rid)
    return {"markdown": engine.ssp_markdown(r),
            "controls": [{**c, "statement": engine.ssp_statement(c)} for c in r["controls"].values()]}


@app.get("/api/run/{rid}/poam.csv", response_class=PlainTextResponse)
def poam_csv(rid: str):
    r = _run(rid)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["POAM ID", "Weakness", "Controls", "Severity", "Source", "Owner", "Scheduled completion", "Status", "Milestones"])
    for i in r["poam"]:
        w.writerow([i["id"], i["weakness"], " ".join(i["controls"]), i["severity"], i["source"], i["owner"],
                    i["scheduled_completion"], i["status"], " | ".join(i["milestones"])])
    return buf.getvalue()


def _job(rid: str, control: str) -> dict:
    ctl = _run(rid)["controls"].get(control)
    if not ctl:
        raise HTTPException(404, "unknown control")
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = {"state": "running"}
    plain = engine.ssp_statement(ctl)

    def work():
        try:
            s, p = draft.prompt(ctl)
            ans = gateway.chat(s, p, visitor=rid)
            why = draft.verify(ctl, ans["text"].strip())
            JOBS[jid] = {"state": "done", "plain": plain, "tier": ans["tier"], "model": ans["model"], "ms": ans["ms"],
                         "accepted": why is None, "reason": why, "text": ans["text"].strip() if why is None else plain}
        except RuntimeError as e:
            JOBS[jid] = {"state": "done", "plain": plain, "accepted": False, "reason": str(e), "text": plain, "tier": "none"}

    threading.Thread(target=work, daemon=True).start()
    if len(JOBS) > 300:
        JOBS.pop(next(iter(JOBS)))
    return {"job": jid}


@app.post("/api/run/{rid}/draft/{control}")
def draft_control(rid: str, control: str):
    return _job(rid, control)


@app.get("/api/job/{jid}")
def job(jid: str):
    if jid not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[jid]


@app.get("/api/selftest")
def selftest():
    return engine.selftest()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
