import copy
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import data, gateway, pipeline, rules, tuning

app = FastAPI(title="Detection blind spot watch")
STATIC = Path(__file__).parent / "static"
SENT = data.day()
# Per visitor, so one reviewer's repair never changes another's page.
STATE: OrderedDict[str, dict] = OrderedDict()


class Visitor(BaseModel):
    visitor: str


class Repair(Visitor):
    fault: str


class Tune(Visitor):
    preset: str


def _state(visitor: str) -> dict:
    s = STATE.setdefault(visitor[:64], {"repaired": set(), "rules": copy.deepcopy(rules.RULES), "stage": "none", "pending": None, "log": []})
    STATE.move_to_end(visitor[:64])
    while len(STATE) > 500:
        STATE.popitem(last=False)
    return s


def _view(s: dict) -> dict:
    parsed, dead = pipeline.deliver(SENT, s["repaired"])
    book = pipeline.ledger(SENT, parsed, dead)
    found = rules.alerts(s["rules"], parsed)
    cover = rules.coverage(s["rules"], book)
    return {
        "customers": data.CUSTOMERS,
        "feeds": data.FEEDS,
        "ledger": book,
        "totals": {"sent": sum(r["sent"] for r in book), "parsed": len(parsed), "dead": len(dead), "missing": sum(r["missing"] for r in book)},
        "fixes": {k: v["fix"] for k, v in pipeline.FAULTS.items()},
        "coverage": cover,
        "covered": sum(c["state"] == "covered" for c in cover),
        "alerts": found,
        "real": sum(not a["false_positive"] for a in found),
        "noise": sum(a["false_positive"] for a in found),
        "ticket": tuning.TICKET,
        "presets": {k: v["label"] for k, v in tuning.PRESETS.items()},
        "stage": s["stage"],
        "log": s["log"],
    }


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": gateway.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/state")
def state(v: Visitor):
    return _view(_state(v.visitor))


@app.post("/api/repair")
def repair(r: Repair):
    if r.fault not in pipeline.FAULTS:
        raise HTTPException(404, "unknown fault")
    s = _state(r.visitor)
    if r.fault not in s["repaired"]:
        s["repaired"].add(r.fault)
        s["log"].append(f"repaired: {pipeline.FAULTS[r.fault]['fix']}")
    return _view(s)


def _hold(s: dict, result: dict) -> dict:
    changed = result.pop("rules")
    s["pending"] = {"rules": changed, "exclude": result["exclude"]} if result["pass"] else None
    s["stage"] = "tested" if result["pass"] else "none"
    return result


def _events(s: dict) -> list[dict]:
    return pipeline.deliver(SENT, s["repaired"])[0]


@app.post("/api/tune")
def tune(t: Tune):
    if t.preset not in tuning.PRESETS:
        raise HTTPException(404, "unknown change")
    s = _state(t.visitor)
    result = tuning.check(tuning.PRESETS[t.preset]["exclude"], s["rules"], _events(s))
    return _hold(s, {**result, "source": "you", "rejected": None, "why": ""})


@app.post("/api/propose")
def propose(v: Visitor, request: Request):
    s = _state(v.visitor)
    who = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return _hold(s, tuning.propose(s["rules"], _events(s), visitor=who))


@app.post("/api/shadow")
def shadow(v: Visitor):
    s = _state(v.visitor)
    if s["stage"] != "tested" or not s["pending"]:
        raise HTTPException(409, "run a change that passes the gate first")
    events = _events(s)
    before, after = rules.alerts(s["rules"], events), rules.alerts(s["pending"]["rules"], events)
    rows = []
    for c, name in data.CUSTOMERS.items():
        was, now = [a for a in before if a["customer"] == c], [a for a in after if a["customer"] == c]
        rows.append({"customer": name, "silenced": len(was) - len(now), "real_kept": sum(not a["false_positive"] for a in now)})
    s["stage"] = "shadow"
    s["log"].append("shadow run: new rule evaluated beside the live one, pages unchanged")
    return {"rows": rows}


@app.post("/api/promote")
def promote(v: Visitor):
    s = _state(v.visitor)
    if s["stage"] != "shadow" or not s["pending"]:
        raise HTTPException(409, "a change must pass the gate and a shadow run before it ships")
    s["rules"], s["stage"] = s["pending"]["rules"], "live"
    s["log"].append(f"approved and shipped: LSASS rule excludes {s['pending']['exclude']}")
    s["pending"] = None
    return _view(s)


@app.post("/api/reset")
def reset(v: Visitor):
    STATE.pop(v.visitor[:64], None)
    return _view(_state(v.visitor))
