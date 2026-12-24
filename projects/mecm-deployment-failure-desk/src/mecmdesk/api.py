from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from mecmdesk import brief, diagnose, gateway, rollout
from mecmdesk import sitedata as sd

app = FastAPI(title="MECM deployment failure desk")
STATIC = Path(__file__).parent / "static"
MAX_VISITORS = 200
_visitors: OrderedDict[str, dict] = OrderedDict()


def visitor(vid: str) -> dict:
    v = _visitors.get(vid)
    if v is None:
        v = _visitors[vid] = {"fixed": frozenset(), "audit": [], "db": None}
        while len(_visitors) > MAX_VISITORS:
            _visitors.popitem(last=False)
    _visitors.move_to_end(vid)
    if v["db"] is None:
        db = sd.build(v["fixed"])
        blocked = {r["Name0"] for r in db.execute("SELECT * FROM v_R_System").fetchall() if diagnose.fault_of(db, dict(r))}
        sd.set_compliance(db, blocked)
        v["db"] = db
    return v


def state(v: dict) -> dict:
    db = v["db"]
    failing: dict[str, list[dict]] = {}
    for r in db.execute("SELECT * FROM v_R_System ORDER BY ResourceID").fetchall():
        fault = diagnose.fault_of(db, dict(r))
        if fault:
            failing.setdefault(fault, []).append(dict(r))
    queue = [{"fault": k, "title": diagnose.CAUSES[k]["title"], "code": diagnose.CAUSES[k]["code"], "count": len(ds),
              "device": ds[0]["Name0"], "site": sd.SITES[ds[0]["Site"]][0], "kind": ds[0]["Kind"]}
             for k, ds in sorted(failing.items(), key=lambda kv: -len(kv[1]))]
    total = db.execute("SELECT COUNT(*) FROM v_R_System").fetchone()[0]
    broken = sum(q["count"] for q in queue)
    return {"total": total, "failing": broken, "queue": queue, "rings": rollout.rings(db), "sites": rollout.sites(db),
            "audit": v["audit"], "fixed": sorted(v["fixed"]), "model": gateway.configured(),
            "thresholds": {"compliance": rollout.MIN_COMPLIANCE, "health": rollout.MIN_HEALTH}}


class Fix(BaseModel):
    fault: str = Field(max_length=20)


class Draft(BaseModel):
    fault: str = Field(max_length=20)
    use_model: bool = False


def open_cause(v: dict, fault: str) -> dict:
    if fault not in diagnose.CAUSES:
        raise HTTPException(404, "unknown fault")
    hit = diagnose.affected(v["db"], fault)
    if not hit:
        raise HTTPException(409, "no device currently has this fault")
    return {**diagnose.CAUSES[fault], "affected": hit}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def get_state(x_visitor: str = Header("anon", max_length=64)) -> dict:
    return state(visitor(x_visitor))


@app.get("/api/diagnose/{name}")
def get_diagnosis(name: str, x_visitor: str = Header("anon", max_length=64)) -> dict:
    out = diagnose.diagnose(visitor(x_visitor)["db"], name.strip().upper()[:20])
    if out is None:
        raise HTTPException(404, "no PC by that name in this site")
    return out


@app.post("/api/change")
def change(body: Draft, x_visitor: str = Header("anon", max_length=64)) -> dict:
    v = visitor(x_visitor)
    return brief.draft(open_cause(v, body.fault), body.use_model, x_visitor)


@app.post("/api/apply")
def apply(body: Fix, x_visitor: str = Header("anon", max_length=64)) -> dict:
    v = visitor(x_visitor)
    cause = open_cause(v, body.fault)
    v["fixed"] = v["fixed"] | {body.fault}
    v["audit"].append(f"Approved and applied in the simulation: {cause['script']} for {len(cause['affected'])} PC(s)")
    v["db"] = None
    return state(visitor(x_visitor))


@app.post("/api/reset")
def reset(x_visitor: str = Header("anon", max_length=64)) -> dict:
    _visitors.pop(x_visitor, None)
    return state(visitor(x_visitor))
