from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import catalog, gateway, scanner

HERE = Path(__file__).parent
MAX_LOG = 200
MAX_ENTRIES = 50

app = FastAPI(title="LLM call inventory")
state: dict = {}


def reset_state():
    state.update(entries=catalog.seed(), log=[])


reset_state()


class Source(BaseModel):
    code: str = Field(max_length=40_000)


class NewEntry(BaseModel):
    provider: str = Field(min_length=1, max_length=40)
    model: str = Field(min_length=1, max_length=120)
    retention_days: int
    baa: bool = False
    features: list[str] = Field(default_factory=list, max_length=len(catalog.FEATURES))
    decision: str = Field(max_length=500)


class GatewayCall(BaseModel):
    service: str = Field(max_length=80)
    provider: str = Field(max_length=40)
    model: str = Field(max_length=120)
    data_class: str
    features: list[str] = Field(default_factory=list, max_length=len(catalog.FEATURES))
    text: str = Field(max_length=4000)


def assess(sites):
    rows = []
    for site in sites:
        problems = catalog.check(state["entries"], site.provider, site.model, site.data_class, site.features)
        if site.direct_key:
            problems.append("The service holds its own provider access and bypasses the gateway.")
        rows.append({**site.as_dict(), "problems": problems, "status": "needs work" if problems else "approved"})
    return {"calls": rows, "total": len(rows), "needs_work": sum(1 for r in rows if r["problems"])}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/inventory")
def inventory():
    sites = []
    for path in sorted((HERE / "sample_services").glob("*.py")):
        sites += scanner.scan_source(path.read_text(), path.name)
    return assess(sites)


@app.post("/api/scan")
def scan(body: Source):
    try:
        return assess(scanner.scan_source(body.code, "pasted.py"))
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise HTTPException(422, f"That is not valid Python: {exc}") from None


@app.get("/api/approved")
def approved():
    return [e.as_dict() for e in state["entries"]]


@app.get("/api/approved.md", response_class=PlainTextResponse)
def approved_markdown():
    return catalog.as_markdown(state["entries"])


@app.post("/api/approved")
def add_approved(body: NewEntry):
    entry = catalog.Entry(**body.model_dump())
    problems = catalog.validate_new(entry)
    if len(state["entries"]) >= MAX_ENTRIES:
        problems.append("The list is full. Press Reset.")
    if problems:
        raise HTTPException(422, " ".join(problems))
    state["entries"] = [e for e in state["entries"] if (e.provider, e.model) != (entry.provider, entry.model)] + [entry]
    return entry.as_dict()


@app.post("/api/gateway")
def gateway_call(body: GatewayCall):
    if body.data_class not in catalog.DATA_CLASSES:
        raise HTTPException(422, "Unknown data class.")
    if len(state["log"]) >= MAX_LOG:
        state["log"] = []
    return gateway.call(state["log"], state["entries"], **body.model_dump())


@app.get("/api/log")
def log():
    return {"records": state["log"], "chain_intact": gateway.verify(state["log"])}


@app.post("/api/reset")
def reset():
    reset_state()
    return {"ok": True}
