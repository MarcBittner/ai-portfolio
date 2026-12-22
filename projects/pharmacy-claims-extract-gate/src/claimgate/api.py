from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from . import db, feeds, pipeline


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.reset()
    yield


app = FastAPI(title="Pharmacy claims extract gate", lifespan=lifespan)


@app.exception_handler(pipeline.Blocked)
def blocked(_: Request, exc: pipeline.Blocked):
    return JSONResponse({"detail": str(exc)}, status_code=409)


def known(client: str) -> str:
    if client not in feeds.CLIENTS:
        raise HTTPException(404, "Unknown client")
    return client


class Mapping(BaseModel):
    source: str = Field(pattern="^amt_plan_paid$")
    target: str = Field(pattern="^plan_paid$")


class SignOff(BaseModel):
    reason: str = Field(min_length=5, max_length=200)


def state(conn) -> dict:
    return {
        "period": feeds.PERIOD,
        "files": pipeline.reconciliation(conn),
        "clients": pipeline.dashboard(conn),
        "runs": conn.execute("SELECT file_name, stage, rows_in, rows_out, ms FROM runs ORDER BY id DESC").fetchall(),
        "extracts": conn.execute(
            "SELECT id, client, rows, plan_paid, sha256 FROM extracts ORDER BY id DESC LIMIT 10"
        ).fetchall(),
    }


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    with db.connect() as conn:
        files = pipeline.reconciliation(conn)
        clients = pipeline.dashboard(conn)
    lines = [f'claimgate_file_loaded{{feed="{f["feed"]}"}} {int(f["matches"])}' for f in files]
    lines += [f'claimgate_extract_blocked{{client="{c["client"]}"}} {int(bool(c["blocked_by"]))}' for c in clients]
    return "\n".join(lines) + "\n"


@app.get("/api/state")
def get_state():
    with db.connect() as conn:
        return state(conn)


@app.post("/api/reset")
def reset():
    db.reset()
    return get_state()


@app.post("/api/feeds/mail/land")
def land_mail():
    with db.connect() as conn:
        pipeline.land(conn, "mail")
        return state(conn)


@app.post("/api/feeds/mail/mapping")
def map_mail(mapping: Mapping):
    with db.connect() as conn:
        pipeline.map_column(conn, "mail", mapping.source, mapping.target)
        return state(conn)


@app.get("/api/clients/{client}/lineage")
def get_lineage(client: str):
    with db.connect() as conn:
        return pipeline.lineage(conn, known(client))


@app.post("/api/clients/{client}/signoff")
def sign(client: str, body: SignOff):
    with db.connect() as conn:
        pipeline.sign_off(conn, known(client), body.reason.strip())
        return state(conn)


@app.post("/api/clients/{client}/publish")
def publish(client: str):
    with db.connect() as conn:
        pipeline.publish(conn, known(client))
        return state(conn)


@app.get("/api/extracts/{extract_id}.csv")
def download(extract_id: int):
    with db.connect() as conn:
        row = conn.execute("SELECT client, body FROM extracts WHERE id = %s", (extract_id,)).fetchone()
    if not row:
        raise HTTPException(404, "No such extract")
    name = f"{row['client']}_{feeds.PERIOD}.csv"
    return Response(row["body"], media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}"'})
