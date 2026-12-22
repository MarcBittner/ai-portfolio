from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from variants import changes, contract, onboard, runtime

app = FastAPI(title="Agent platform cloud variants")
STATIC = Path(__file__).parent / "static"


class Customer(BaseModel):
    customer: str = Field(max_length=40)
    cloud: str
    region: str
    size: str
    network_cidr: str = Field(max_length=18)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/matrix")
def matrix():
    return contract.matrix()


@app.get("/api/files/{cloud}", response_class=PlainTextResponse)
def files(cloud: str):
    if cloud not in contract.CLOUDS:
        raise HTTPException(404, "unknown cloud")
    return "\n".join(f"### {path}\n{text}" for path, text in contract.load_files(cloud).items())


@app.get("/api/changes")
def change_list():
    return [{"id": k, "title": v[1], "cloud": contract.CLOUDS[v[0]]} for k, v in changes.CHANGES.items()]


@app.post("/api/changes/{change_id}")
def change_review(change_id: str):
    if change_id not in changes.CHANGES:
        raise HTTPException(404, "unknown change")
    return changes.review(change_id)


@app.get("/api/regions")
def regions():
    return onboard.REGIONS


@app.post("/api/onboard")
def onboard_customer(c: Customer):
    try:
        return onboard.onboard(c.customer, c.cloud, c.region, c.size, c.network_cidr)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/run")
def agent_run(kill: bool = True, idempotency: bool = True):
    return runtime.run(kill_after_step=2 if kill else None, idempotency=idempotency)
