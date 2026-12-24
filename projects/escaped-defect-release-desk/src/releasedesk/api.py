import secrets
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import Cookie, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse

from . import gate, llm, signals
from .data import COMPONENTS, HISTORY, RELEASES

app = FastAPI(title="Escaped defect release desk")
STATIC = Path(__file__).parent / "static"
_visitors: OrderedDict[str, dict] = OrderedDict()
_lock = threading.Lock()


def visitor(response: Response, sid: str | None) -> dict:
    with _lock:
        if not sid or sid not in _visitors:
            sid = secrets.token_urlsafe(16)
            _visitors[sid] = {"drafts": {}, "tests": [], "rejected": 0, "calls": 0}
            response.set_cookie("sid", sid, httponly=True, samesite="lax", max_age=21600)
            while len(_visitors) > 300:
                _visitors.popitem(last=False)
        _visitors.move_to_end(sid)
        return _visitors[sid]


def find(cluster_id: str) -> dict:
    for c in signals.all_clusters():
        if c["id"] == cluster_id:
            return c
    raise HTTPException(404, "no such group")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/releases")
def releases():
    return [{"id": k, "title": v["title"]} for k, v in RELEASES.items()]


@app.get("/api/plan")
def plan(response: Response, release: str = "2026.12.3", budget: int = 60, sid: str | None = Cookie(None)):
    if release not in RELEASES:
        raise HTTPException(404, "no such release")
    return gate.plan(release, max(0, min(budget, 200)), visitor(response, sid)["tests"])


@app.get("/api/signals")
def signal_list(response: Response, sid: str | None = Cookie(None)):
    v = visitor(response, sid)
    tests = gate.suite(v["tests"])
    out = []
    for c in signals.all_clusters():
        new = next((t for t in v["tests"] if t["cluster"] == c["id"]), None)
        old = [t for t in gate.covering(c, tests) if not new or t != new["id"]]
        out.append({**c, "name": COMPONENTS[c["component"]][0], "existing": old, "draft": v["drafts"].get(c["id"]), "approved": new})
    return {"clusters": out, "accuracy": signals.accuracy(signals.cluster())}


@app.post("/api/signals/{cluster_id}/draft")
def make_draft(cluster_id: str, response: Response, sid: str | None = Cookie(None)):
    c, v = find(cluster_id), visitor(response, sid)
    if v["calls"] >= 20:
        raise HTTPException(429, "draft limit reached for this visit")
    v["calls"] += 1
    v["drafts"][cluster_id] = llm.draft(c, COMPONENTS[c["component"]][0])
    return v["drafts"][cluster_id]


@app.post("/api/signals/{cluster_id}/{verdict}")
def review(cluster_id: str, verdict: str, response: Response, sid: str | None = Cookie(None)):
    c, v = find(cluster_id), visitor(response, sid)
    if verdict not in ("approve", "reject"):
        raise HTTPException(404, "approve or reject")
    d = v["drafts"].pop(cluster_id, None)
    if not d:
        raise HTTPException(409, "draft the test first")
    if verdict == "reject":
        v["rejected"] += 1
        return {"rejected": cluster_id}
    test_id = "RG-" + cluster_id[2:]
    test = {"id": test_id, "component": c["component"], "title": d["title"], "minutes": 4, "critical": False, "flaky": False, "tags": "", "cluster": cluster_id,
            "by": d["by"], "stub": llm.pytest_stub(test_id, d)}
    v["tests"] = [t for t in v["tests"] if t["cluster"] != cluster_id] + [test]
    return test


@app.get("/api/metrics")
def metrics(response: Response, sid: str | None = Cookie(None)):
    v = visitor(response, sid)
    tests = gate.suite(v["tests"])
    clusters = signals.all_clusters()
    coverage = [{"name": name, "platform": platform, "tests": sum(t["component"] == k for t in tests), "stable": sum(t["component"] == k and not t["flaky"] for t in tests),
                 "reported": sum(c["component"] == k for c in clusters), "new": sum(t["component"] == k for t in v["tests"])} for k, (name, platform, _) in COMPONENTS.items()]
    keys = ("release", "escaped", "regressions", "rollbacks", "triage_hours")
    return {"history": [dict(zip(keys, h, strict=True)) for h in HISTORY], "coverage": coverage, "approved": len(v["tests"]), "rejected": v["rejected"],
            "overdue": sum(c["overdue"] for c in clusters), "open": len(clusters)}


@app.post("/api/reset")
def reset(response: Response, sid: str | None = Cookie(None)):
    v = visitor(response, sid)
    v.update(drafts={}, tests=[], rejected=0)
    return {"ok": True}
