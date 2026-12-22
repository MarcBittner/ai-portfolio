import difflib
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .fleet import BASE_LAYERS, ENVS, clusters, effective
from .plan import BadChange, apply_change, layer_choices, plan
from .render import COMPONENTS, FILES

app = FastAPI(title="Cluster layer change desk")
STATIC = Path(__file__).parent / "static"
MAX_RUNS = 200
RUNS: "OrderedDict[str, dict]" = OrderedDict()

PRESETS = [
    {"id": "bigger", "label": "Bigger prod nodes", "layer": "environment:prod", "key": "nodes.size",
     "value": "standard-16"},
    {"id": "scrape", "label": "Trim scrape jobs to save metrics cost", "layer": "global", "key": "obs.scrape",
     "value": "kube-state-metrics,ingress-nginx,cert-manager,coredns,otel-collector"},
    {"id": "upgrade", "label": "Upgrade Kubernetes to 1.32", "layer": "global", "key": "kubernetes.version",
     "value": "1.32"},
    {"id": "certs", "label": "Warn earlier on certificates", "layer": "global", "key": "alerts.cert_days",
     "value": "30"},
]


class Change(BaseModel):
    layer: str
    key: str
    value: str


def _change_error(err: BadChange):
    raise HTTPException(422, str(err))


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"layers": layer_choices(), "keys": sorted(BASE_LAYERS["global"]), "presets": PRESETS,
            "current": BASE_LAYERS["global"]}


@app.get("/api/fleet")
def fleet():
    out = []
    for c in clusters():
        eff = effective(BASE_LAYERS, c)
        blind = [a for job, _, a, _, _ in COMPONENTS.values() if job not in eff["obs.scrape"][0]]
        out.append({**c, "version": eff["kubernetes.version"][0],
                    "overrides": sorted(BASE_LAYERS.get(f"cluster:{c['name']}", {})), "blind": blind})
    return out


@app.post("/api/runs")
def create_run(change: Change):
    try:
        result = plan(BASE_LAYERS, change.layer, change.key, change.value)
    except BadChange as err:
        _change_error(err)
    run = {"id": uuid.uuid4().hex[:8], "applied": [], **result}
    RUNS[run["id"]] = run
    while len(RUNS) > MAX_RUNS:
        RUNS.popitem(last=False)
    return _view(run)


def _run(run_id: str) -> dict:
    if run_id not in RUNS:
        raise HTTPException(404, "That plan has expired. Press Preview change again.")
    return RUNS[run_id]


def _next_wave(run: dict) -> str | None:
    for env in ENVS:
        if env not in run["applied"] and any(s["env"] == env and s["changes"] for s in run["stacks"]):
            return env
    return None


def _view(run: dict) -> dict:
    wave = _next_wave(run)
    blocked = [s["name"] for s in run["stacks"] if s["env"] == wave and s["gate"] == "blocked"]
    return {**run, "next": wave, "next_blocked": blocked}


@app.post("/api/runs/{run_id}/advance")
def advance(run_id: str, approve: bool = False):
    run = _run(run_id)
    view = _view(run)
    if view["next"] is None:
        raise HTTPException(409, "Nothing left to apply.")
    if view["next_blocked"]:
        raise HTTPException(409, f"{view['next']} has {len(view['next_blocked'])} blocked stack(s). Fix the change.")
    if view["next"] == "prod" and not approve:
        raise HTTPException(409, "prod needs an approval.")
    run["applied"].append(view["next"])
    return _view(run)


@app.get("/api/clusters/{name}")
def cluster(name: str, run_id: str | None = None):
    c = next((c for c in clusters() if c["name"] == name), None)
    if c is None:
        raise HTTPException(404, "unknown cluster")
    before = effective(BASE_LAYERS, c)
    after = before
    if run_id:
        run = _run(run_id)
        after = effective(apply_change(BASE_LAYERS, run["layer"], run["key"], run["value"]), c)
    files = {}
    for filename, render in FILES.items():
        old, new = render(c, before), render(c, after)
        diff = "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), "now", "after", n=2))
        files[filename] = {"content": new, "diff": diff}
    config = [{"key": k, "value": v, "layer": layer} for k, (v, layer) in sorted(after.items())]
    return {**c, "config": config, "files": files}
