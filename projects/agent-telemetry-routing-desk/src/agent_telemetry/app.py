from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import __version__, core, data

HERE = Path(__file__).parent
RUNS = data.runs()
EVENTS = data.events()
app = FastAPI(title="Agent telemetry routing desk", version=__version__)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/runs")
def runs():
    return core.summarise_runs(RUNS)


@app.get("/api/runs/{run_id}")
def run(run_id: str):
    for r in RUNS:
        if r["id"] == run_id:
            return {"run": r, "analysis": core.analyse_trace(r)}
    raise HTTPException(404, "unknown run")


@app.get("/api/routing/presets")
def presets():
    return {"all-to-siem": core.DEFAULT_POLICY, "tuned": core.TUNED_POLICY, "audit-kept-local": core.AUDIT_LOCAL}


@app.post("/api/routing")
def routing(policy: list = Body(...)):
    try:
        return core.route(EVENTS, policy)
    except core.PolicyError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/cluster")
def cluster():
    nodes = data.nodes()
    return {"cluster": data.CLUSTER, "nodes": nodes, "firing": core.evaluate_alerts(nodes)}


@app.get("/api/boundary")
def boundary():
    return core.check_boundary(data.EXPORTERS)
