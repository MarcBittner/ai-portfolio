import re
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import bpmn, evals, improve, ir, llm
from .scenarios import SCENARIOS
from .sim import mine, simulate, truth_fn

app = FastAPI(title="process-to-bpmn-improvement-loop")
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 200


def session(sid: str) -> dict:
    if sid not in SESSIONS:
        if len(SESSIONS) >= MAX_SESSIONS:
            SESSIONS.popitem(last=False)
        SESSIONS[sid] = {"audit": []}
    SESSIONS.move_to_end(sid)
    return SESSIONS[sid]


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "")


def audit(s, what, **kw):
    s["audit"].append({"t": time.strftime("%H:%M:%S", time.gmtime()), "event": what, **kw})


def view(s, highlight=None):
    xml = bpmn.to_xml(s["proc"], s["title"])
    return {"svg": bpmn.to_svg(s["proc"], highlight, s.get("svgn", "")), "lint": bpmn.lint(xml),
            "counts": ir.counts(s["proc"]), "xml_bytes": len(xml)}


class Generate(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    scenario: str | None = None
    text: str | None = Field(default=None, max_length=2500)
    use_model: bool = False


class Sid(BaseModel):
    sid: str = Field(min_length=4, max_length=64)


class Decide(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    proposal: str
    decision: str = Field(pattern="^(approve|reject)$")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/scenarios")
def scenarios():
    return [{"key": k, "title": v["title"], "text": v["text"]} for k, v in SCENARIOS.items()]


@app.post("/api/generate")
def generate(g: Generate, request: Request):
    s = session(g.sid)
    key = g.scenario if g.scenario in SCENARIOS else None
    text = (g.text or (SCENARIOS[key]["text"] if key else "")).strip()
    if key and text != SCENARIOS[key]["text"].strip():
        key = None
    if len(text.strip()) < 10:
        raise HTTPException(422, "describe the process in a few sentences")
    first_pass, steps = ir.parse(text)
    labels = {"parser": "rules", "model": None}
    if g.use_model and steps:
        try:
            kinds, rep = llm.classify_steps([x.text for x in steps], visitor(request))
            first_pass, steps = ir.parse(text, kinds)
            labels = {"parser": f"model classified {len(kinds)} of {len(steps)} steps, rules did the rest",
                      "model": rep.source()}
        except llm.Unavailable as e:
            labels = {"parser": f"rules (model unavailable: {e})", "model": None}
    if not steps:
        raise HTTPException(422, "no steps found")
    title = SCENARIOS[key]["title"] if key else "Custom process"
    s.update(proc=first_pass, scenario=key, title=title, original=first_pass, applied=[], text=text,
             mined=None, props=None, events=None)
    s["audit"].clear()
    audit(s, "generated", source=labels["parser"], steps=len(steps))
    out = view(s)
    out.update(labels=labels, title=s["title"], has_log=bool(s["scenario"]),
               steps=[{"name": x.name, "kind": x.kind, "who": x.who, "source": x.source} for x in steps])
    return out


def grounded(text: str, facts: str) -> bool:
    return all(n in facts for n in re.findall(r"\d+(?:\.\d+)?", text))


@app.post("/api/explain")
def explain(g: Sid, request: Request):
    s = session(g.sid)
    if "proc" not in s:
        raise HTTPException(409, "generate a process first")
    names = [t["name"] for t in ir.walk(s["proc"]["blocks"])]
    n_gw = ir.counts(s["proc"])["gateways"]
    facts = (f"The process has {len(names)} steps and {n_gw} decisions. Steps in order: " + "; ".join(names)
             + ". Decisions: " + "; ".join(b["cond"] for b in _splits(s["proc"]["blocks"])) + ".")
    fallback = (f"This process has {len(names)} steps and {n_gw} decision(s). "
                f"It starts with '{names[0]}' and ends with '{names[-1]}'.")
    try:
        rep = llm.narrate("Explain this business process to a non-technical manager in 2 short sentences. "
                          "Use only the steps given.", facts, visitor(request), 90)
        text, src = rep.text.strip(), rep.source()
        if not grounded(text, facts):
            text = fallback
            src = f"template (model wording rejected: numbers not in the facts, {rep.source()})"
    except llm.Unavailable as e:
        text, src = fallback, f"template (model unavailable: {e})"
    return {"text": text, "source": src, "facts": facts}


def _splits(blocks):
    for b in blocks:
        if b["t"] == "split":
            yield b
            yield from _splits(b["then"])
            yield from _splits(b["else"])


@app.post("/api/mine")
def mine_log(g: Sid):
    s = session(g.sid)
    if s.get("scenario") not in SCENARIOS:
        raise HTTPException(409, "only the three sample processes have a production log")
    truth = SCENARIOS[s["scenario"]]["truth"]
    s["events"] = simulate(s["proc"], truth_fn(truth), truth["branch"], 4242, truth_mode=True)
    s["mined"] = mine(s["events"])
    s["branch"] = improve.branch_from_log(s["events"], s["proc"])
    s["props"] = improve.propose(s["mined"], s["proc"])
    s["base"] = improve.replay(s["original"], s["mined"], s["branch"])
    audit(s, "mined", cases=s["mined"]["cases"], proposals=len(s["props"]))
    return {"mined": s["mined"], "proposals": s["props"], "baseline": s["base"],
            "log_sample": [{k: (round(v, 1) if isinstance(v, float) else v) for k, v in e.items()}
                           for e in s["events"][:8]]}


@app.post("/api/narrate")
def narrate(g: Sid, request: Request):
    s = session(g.sid)
    if not s.get("props"):
        return {"items": []}
    items = []
    for p in s["props"]:
        fallback = f"{p['title']}: {p['evidence']}."
        try:
            rep = llm.narrate("Write ONE plain sentence telling a business owner why this change is "
                              "worth approving. Use only the facts given, no new numbers.",
                              f"Change: {p['change']}. Evidence: {p['evidence']}.", visitor(request), 60)
            text = rep.text.strip()
            if grounded(text, p["change"] + " " + p["evidence"]):
                items.append({"id": p["id"], "text": text, "source": rep.source()})
            else:
                why = f"template (model wording rejected: numbers not in the evidence, {rep.source()})"
                items.append({"id": p["id"], "text": fallback, "source": why})
        except llm.Unavailable as e:
            why = f"template (model unavailable: {e})"
            items.append({"id": p["id"], "text": fallback, "source": why})
    return {"items": items}


@app.post("/api/decide")
def decide(d: Decide):
    s = session(d.sid)
    prop = next((p for p in s.get("props") or [] if p["id"] == d.proposal), None)
    if not prop:
        raise HTTPException(404, "unknown proposal")
    if any(a.get("proposal") == d.proposal for a in s["audit"] if a["event"] in ("approved", "rejected")):
        raise HTTPException(409, "already decided")
    audit(s, "approved" if d.decision == "approve" else "rejected", proposal=d.proposal, title=prop["title"])
    if d.decision == "approve":
        s["proc"] = improve.apply(s["proc"], prop)
        s["applied"].append(d.proposal)
    after = improve.replay(s["proc"], s["mined"], s["branch"])
    s["svgn"] = f"{len(s['audit'])}"
    changed = {x.split(":")[1] + suf for x in s["applied"] for suf in ("", "a", "c")}
    out = view(s, changed)
    out.update(before=s["base"], after=after, gain=improve.gain(s["base"], after),
               audit=s["audit"], applied=s["applied"])
    return out


@app.get("/api/bpmn")
def download(sid: str):
    s = SESSIONS.get(sid)
    if not s or "proc" not in s:
        raise HTTPException(404, "no process for this session")
    return Response(bpmn.to_xml(s["proc"], s["title"]), media_type="application/xml",
                    headers={"content-disposition": 'attachment; filename="process.bpmn"'})


@app.get("/api/audit")
def get_audit(sid: str):
    return {"audit": SESSIONS.get(sid, {}).get("audit", [])}


@app.get("/api/eval")
def run_eval(degrade: bool = False):
    return JSONResponse(evals.run(degrade))


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
