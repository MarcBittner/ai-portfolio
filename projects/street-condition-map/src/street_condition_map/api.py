"""FastAPI service: read-only map queries, a tile endpoint, and a model that may only propose a validated spec."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from street_condition_map import (
    __version__,
    data,
    evalrun,
    geo,
    llm,
    narrate,
    nl,
    query,
    samples,
    tiles,
)

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="street-condition-map", version=__version__)
_eval: dict = {}


class Ask(BaseModel):
    question: str = Field(max_length=300)
    model: bool = False


def spec_from_params(cat: str, status: str, district: str, landmark: str, radius: int,
                     conf: float, sev: int) -> query.Spec:
    try:
        return query.validate({"categories": [c for c in cat.split(",") if c], "status": status or "any",
                               "district": district or None, "landmark": landmark or None,
                               "radius_m": radius, "min_confidence": conf, "min_severity": sev})
    except query.SpecError as e:
        raise HTTPException(422, str(e)) from e


def label_for(s: query.Spec) -> str:
    kinds = ", ".join(data.CATEGORIES[c].lower() for c in s.categories) or "conditions"
    bits = [f"{s.status} {kinds}" if s.status != "any" else kinds]
    if s.district:
        bits.append(f"in {s.district}")
    if s.landmark:
        bits.append(f"within {s.radius_m} m of {data.LANDMARKS[s.landmark][0]}")
    return " ".join(bits)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY),
            "detections": len(data.DETECTIONS)}


@app.get("/api/meta")
def meta():
    return {
        "city": "Brightwater (fictional)", "side_m": geo.SIDE, "width_m": geo.WIDTH_M, "height_m": geo.HEIGHT_M,
        "max_zoom": geo.MAX_ZOOM, "passes": data.PASSES, "categories": data.CATEGORIES,
        "districts": {n: {"x": v[0], "y": v[1]} for n, v in data.DISTRICTS.items()},
        "landmarks": {k: {"name": v[0], "x": v[1], "y": v[2]} for k, v in data.LANDMARKS.items()},
        "streets": data.streets(), "guided": samples.GUIDED, "total": len(data.DETECTIONS),
        "gateway": bool(llm.GATEWAY),
    }


@app.get("/api/tiles/{z}/{x}/{y}")
def get_tile(z: int, x: int, y: int, cat: str = "", status: str = "any", district: str = "",
             landmark: str = "", radius: int = 500, conf: float = 0.0, sev: int = 1):
    if not geo.valid_tile(z, x, y):
        raise HTTPException(404, "no such tile")
    return tiles.tile(z, x, y, spec_from_params(cat, status, district, landmark, radius, conf, sev))


@app.get("/api/detection/{det_id}")
def detection(det_id: int):
    d = data.BY_ID.get(det_id)
    if not d:
        raise HTTPException(404, "unknown detection")
    return query.point_json(d) | {"passes_seen": data.PASSES[d.first_pass: d.last_pass + 1]}


def model_spec(question: str, visitor: str) -> tuple[query.Spec | None, dict]:
    info: dict = {"parser": "rules", "tier": None, "label": None, "note": None}
    try:
        text, tier, label = llm.chat(nl.SYSTEM, question, 140, visitor)
    except llm.GatewayUnavailable as e:
        info["note"] = f"model unavailable ({e}); the keyword parser answered"
        return None, info
    info["tier"], info["label"] = tier, label
    obj = llm.parse_object(text)
    try:
        spec = nl.constrain(query.validate(obj), question)
    except query.SpecError as e:
        info["note"] = f"model reply rejected ({e}); the keyword parser answered"
        return None, info
    info["parser"] = "model"
    return spec, info


@app.post("/api/ask")
def ask(req: Ask, x_visitor_id: str = Header(default="")):
    q = req.question.strip()
    if not q:
        raise HTTPException(422, "empty question")
    if nl.is_action(q):
        return {"refused": True, "reason": "This tool only reads the map. It cannot send, change, delete or "
                                           "act on anything, so the request was not run and no model was called."}
    spec, info = (None, {"parser": "rules", "tier": None, "label": None, "note": None})
    if req.model:
        spec, info = model_spec(q, x_visitor_id)
    if spec is None:
        try:
            spec = nl.parse(q)
        except query.SpecError as e:
            return {"refused": True, "reason": str(e)} | {"parse": info}
    rows = query.run(spec)
    facts = query.facts(rows)
    text, source = narrate.template(facts, label_for(spec)), "code"
    narration = {"source": source, "tier": None, "label": None, "note": None, "rejected": []}
    if req.model and facts["total"]:
        try:
            raw, tier, lab = llm.chat("You summarise map query results for a city official. Be brief and plain.",
                                      narrate.prompt(q, facts), 90, x_visitor_id)
            ok, problems = narrate.check(raw, facts)
            if ok:
                text, narration = ok, narration | {"source": "model", "tier": tier, "label": lab}
            else:
                narration["rejected"] = problems
                narration["note"] = "model text rejected; showing the text written by code"
        except llm.GatewayUnavailable as e:
            narration["note"] = f"model unavailable ({e}); showing the text written by code"
    return {"refused": False, "spec": spec.as_dict(), "sql": query.to_sql(spec), "facts": facts,
            "answer": text, "narration": narration, "parse": info, "label": label_for(spec),
            "tile_params": {"cat": ",".join(spec.categories), "status": spec.status,
                            "district": spec.district or "", "landmark": spec.landmark or "",
                            "radius": spec.radius_m, "conf": spec.min_confidence, "sev": spec.min_severity}}


@app.get("/api/eval")
def eval_report(refresh: bool = Query(default=False)):
    if refresh or not _eval:
        _eval.clear()
        _eval.update(evalrun.score())
    return _eval


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
