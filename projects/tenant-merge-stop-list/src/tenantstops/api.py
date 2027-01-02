from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from tenantstops import views

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Tenant merge stop list", docs_url=None, redoc_url=None, openapi_url=None)


class Approval(BaseModel):
    first: str = Field(max_length=20)
    fingerprint: str = Field(max_length=64)


def _known(first: str) -> str:
    if first not in views.choices():
        raise HTTPException(422, "No account of that name.")
    return first


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/start")
def start() -> dict:
    return views.start()


@app.get("/api/show")
def show(first: str = views.START) -> dict:
    return views.show(_known(first))


@app.post("/api/approve")
def approve(body: Approval):
    result = views.show(_known(body.first))
    if body.fingerprint != result["fingerprint"]:
        return JSONResponse({"detail": "The list has changed since you saw it. Here is the new one.",
                             "result": result}, status_code=409)
    if not result["approvable"]:
        raise HTTPException(422, result["refusal"])
    return {"detail": f"Approved: {result['name']} on Saturday, {result['saturday']}, this list and these files. "
                      "Approving here starts nothing."}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
