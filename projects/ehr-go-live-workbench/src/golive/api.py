from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import __version__, agent, ops, pipeline, selftest, world

HERE = Path(__file__).parent
app = FastAPI(title="ehr-go-live-workbench", version=__version__)
store = ops.Store()


def _p(pid: str) -> world.Practice:
    try:
        return world.get(pid)
    except KeyError:
        raise HTTPException(404, "no such practice") from None


def _ctx(pid: str, sid: str) -> ops.Context:
    return ops.Context(_p(pid), store.cfg(sid, pid))


class SendIn(BaseModel):
    raw: str


class CfgIn(BaseModel):
    config: dict


@app.get("/health")
def health() -> dict:
    return {"ok": True, "version": __version__}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/practices")
def practices(x_sid: str = Header("anon")) -> list[dict]:
    out = []
    for p in world.all_practices().values():
        s = store.session(x_sid)
        out.append({"id": p.id, "name": p.name, "specialty": p.specialty, "city": p.city, "ehr": p.ehr, "calls_per_day": p.calls_per_day, "agents": p.agents,
                    "live": p.id in s["live"], "touched": p.id in s["cfg"]})
    return out


@app.get("/api/practices/{pid}")
def practice(pid: str, x_sid: str = Header("anon")) -> dict:
    p = _p(pid)
    return {"id": p.id, "name": p.name, "specialty": p.specialty, "city": p.city, "tz": p.tz, "ehr": p.ehr, "ehr_note": p.ehr_note, "phone_stack": p.phone_stack,
            "calls_per_day": p.calls_per_day, "agents": p.agents, "patients": len(p.patients), "feed_size": len(p.feed),
            "types": [{"id": t.id, "name": t.name, "minutes": t.minutes, "cpt": t.cpt, "prior_auth": t.prior_auth, "new_patient": t.new_patient} for t in p.types],
            "ehr_codes": p.ehr_codes, "providers": [{"id": x.id, "name": x.name, "types": x.types, "days": list(x.days)} for x in p.providers],
            "config": store.cfg(x_sid, pid), "initial": p.initial, "live": pid in store.session(x_sid)["live"]}


@app.put("/api/practices/{pid}/config")
def put_config(pid: str, body: CfgIn, x_sid: str = Header("anon")) -> dict:
    p = _p(pid)
    try:
        cfg = ops.validate_config(p, {**store.cfg(x_sid, pid), **body.config})
    except ops.ConfigError as exc:
        raise HTTPException(422, str(exc)) from exc
    store.set_cfg(x_sid, pid, cfg)
    return {"config": cfg}


@app.post("/api/practices/{pid}/reset")
def reset(pid: str, x_sid: str = Header("anon")) -> dict:
    p = _p(pid)
    store.set_cfg(x_sid, pid, ops.validate_config(p, p.initial))
    return {"config": store.cfg(x_sid, pid)}


@app.get("/api/practices/{pid}/feed")
def feed(pid: str, x_sid: str = Header("anon")) -> dict:
    p, cfg = _p(pid), store.cfg(x_sid, pid)
    res = pipeline.run_feed(p, cfg)
    rows = []
    for r in res["rows"]:
        n = r["r"]["normalized"] or {}
        rows.append({"id": r["id"], "kind": r["kind"], "expect_ack": r["expect_ack"], "ack": r["ack"], "failing": r["failing"], "ok": r["ack"] == r["expect_ack"] and not r["failing"],
                     "patient": f"{n.get('given', '')} {n.get('family', '')}".strip(), "start_utc": n.get("start_utc", "")})
    ok = sum(r["ok"] for r in rows)
    classes: dict[str, int] = {}
    for r in rows:
        for f in r["failing"]:
            classes[f] = classes.get(f, 0) + 1
    return {"rows": rows, "ok": ok, "total": len(rows), "classes": classes, "latency": res["latency"]}


@app.get("/api/practices/{pid}/messages/{mid}")
def message(pid: str, mid: str, x_sid: str = Header("anon")) -> dict:
    p, cfg = _p(pid), store.cfg(x_sid, pid)
    m = next((x for x in p.feed if x["id"] == mid), None)
    if m is None:
        raise HTTPException(404, "no such message")
    r = pipeline.process(p, cfg, m["raw"], m["truth"])
    return {"id": mid, "raw": m["raw"].replace("\r", "\n"), "truth": m["truth"], **{k: r[k] for k in ("ack_code", "ack", "normalized", "resource", "outcome", "stages")}}


@app.post("/api/practices/{pid}/send")
def send(pid: str, body: SendIn, x_sid: str = Header("anon")) -> dict:
    if len(body.raw) > 20000:
        raise HTTPException(413, "message too large")
    p, cfg = _p(pid), store.cfg(x_sid, pid)
    r = pipeline.process(p, cfg, body.raw)
    return {k: r[k] for k in ("ack_code", "ack", "normalized", "resource", "outcome", "stages")}


@app.get("/api/practices/{pid}/scenarios")
def scenarios(pid: str, x_sid: str = Header("anon")) -> dict:
    p, cfg = _p(pid), store.cfg(x_sid, pid)
    res = agent.suite(p, cfg)
    return {"scenarios": [{k: r[k] for k in ("id", "title", "patient", "expect", "outcome", "passed", "reason", "ms")} for r in res]}


@app.get("/api/practices/{pid}/scenarios/{sid}")
def scenario(pid: str, sid: str, x_sid: str = Header("anon")) -> dict:
    p, cfg = _p(pid), store.cfg(x_sid, pid)
    if sid not in {s["id"] for s in agent.scenarios(p)}:
        raise HTTPException(404, "no such scenario")
    return agent.run(p, cfg, sid)


@app.get("/api/practices/{pid}/tickets")
def tickets(pid: str, x_sid: str = Header("anon")) -> dict:
    return {"tickets": ops.tickets(_ctx(pid, x_sid))}


@app.post("/api/practices/{pid}/tickets/{tid}/fix")
def fix(pid: str, tid: str, x_sid: str = Header("anon")) -> dict:
    p = _p(pid)
    before = ops.tickets(ops.Context(p, store.cfg(x_sid, pid)))
    t = next((x for x in before if x["id"] == tid), None)
    if t is None:
        raise HTTPException(404, "no such ticket")
    cfg = ops.validate_config(p, ops.apply_patch(store.cfg(x_sid, pid), t["fix"]))
    store.set_cfg(x_sid, pid, cfg)
    after = ops.tickets(ops.Context(p, cfg))
    return {"before": t["evidence"], "after": next(x for x in after if x["id"] == tid), "config": cfg}


@app.get("/api/practices/{pid}/gate")
def gate(pid: str, x_sid: str = Header("anon")) -> dict:
    ctx = _ctx(pid, x_sid)
    g = ops.gate(ctx)
    g["tickets_open"] = sum(t["open"] for t in ops.tickets(ctx))
    return g


@app.post("/api/practices/{pid}/golive")
def golive(pid: str, x_sid: str = Header("anon")) -> dict:
    p = _p(pid)
    cfg = store.cfg(x_sid, pid)
    ctx = ops.Context(p, cfg)
    g = ops.gate(ctx)
    if not g["ready"]:
        raise HTTPException(409, f"gate is closed: {g['blockers']} blocking check(s) failing")
    rec = ops.golive_record(p, cfg, ctx, g)
    s = store.session(x_sid)
    issues = {"LKS-1": "tz", "LKS-2": "pa", "MPL-1": "id", "MPL-2": "type", "HSS-1": "ins", "HSS-2": "escalate"}
    found = [issues[t["id"]] for t in ops.tickets(ops.Context(p, p.initial))]
    s["live"][pid] = {"name": p.name, "specialty": p.specialty, "ehr": p.ehr.split(" ")[0] + "-style", "days": 8, "issues": found}
    return rec


@app.get("/api/patterns")
def patterns(x_sid: str = Header("anon")) -> dict:
    return ops.patterns(list(store.session(x_sid)["live"].values()))


@app.get("/api/selftest")
def run_selftest() -> dict:
    return selftest.run()
