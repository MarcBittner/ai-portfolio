import base64
import io
import json
from pathlib import Path

import torch
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .evaluate import gate, predict, propose, score
from .model import DocModel
from .synth import FIELDS, LABELS, SEEN, UNSEEN, H, W, make_doc, render
from .train import ART, SLICES, VARIANTS

torch.set_num_threads(1)
CARD = json.loads((ART / "results.json").read_text())
MODELS = {}
for _key, _spec in VARIANTS.items():
    _m = DocModel(_spec["use"])
    _m.load_state_dict(torch.load(ART / f"{_key}.pt", weights_only=True))
    MODELS[_key] = _m.eval()

SAMPLES = {
    "a": ("Statement 1: a layout seen in training, no column headings", 30005, "C"),
    "b": ("Statement 2: a layout seen in training", 30001, "B"),
    "c": ("Statement 3: a layout seen in training, no column headings", 30018, "A"),
    "d": ("Statement 4: a layout the models never saw", 40003, UNSEEN),
}
NAMES = {"borrower": "Borrower name", "employer": "Employer", "pay_date": "Pay date", "gross_pay": "Gross pay, this period", "deductions": "Deductions, this period", "net_pay": "Net pay, this period", "ytd_gross": "Gross pay, year to date"}
MONEY_FIELDS = ("gross_pay", "deductions", "net_pay", "ytd_gross")

app = FastAPI(title="Income document model lab")


class Read(BaseModel):
    sample: str = "a"
    model: str = "multimodal"
    shading: bool = True
    noise: bool = False


class Compare(BaseModel):
    candidate: str
    production: str


class Rerun(BaseModel):
    model: str
    seed: int = Field(default=1, ge=1, le=9999)


def check_model(key):
    if key != "rules" and key not in MODELS:
        raise HTTPException(404, "unknown model")
    return MODELS.get(key)


def amount(text):
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return None


def arithmetic(values):
    """The page's own sums. A field that breaks them goes to a person, whatever the model's confidence."""
    n = {k: amount(values[k]) if values.get(k) else None for k in MONEY_FIELDS}
    failed = {}
    if None in (n["gross_pay"], n["deductions"], n["net_pay"]) or abs(n["gross_pay"] - n["deductions"] - n["net_pay"]) > 0.011:
        failed.update(dict.fromkeys(("gross_pay", "deductions", "net_pay"), "gross minus deductions does not equal net"))
    if n["gross_pay"] is None or n["ytd_gross"] is None or n["ytd_gross"] < n["gross_pay"]:
        failed["ytd_gross"] = "year to date is smaller than this period, or is not an amount"
    return failed


def whole_name(doc, j):
    """The model picks one word of a name; show the words printed tight against it too. Labels are not consulted."""
    line = sorted((w for w in doc.words if w.y == doc.words[j].y), key=lambda w: w.x)
    runs = [[line[0]]]
    for w in line[1:]:
        last = runs[-1][-1]
        if w.x - last.x - last.w <= 8:
            runs[-1].append(w)
        else:
            runs.append([w])
    return next(r for r in runs if doc.words[j] in r)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/meta")
def meta():
    return {"samples": {k: v[0] for k, v in SAMPLES.items()}, "slices": list(SLICES), "card": CARD}


@app.post("/api/read")
def read(req: Read):
    model = check_model(req.model)
    if req.sample not in SAMPLES:
        raise HTTPException(404, "unknown sample")
    _, seed, template = SAMPLES[req.sample]
    doc = make_doc(seed, template if template in (*SEEN, UNSEEN) else None)
    noise = 0.25 if req.noise else 0.0
    image = render(doc, req.shading, noise)
    buf = io.BytesIO()
    image.save(buf, "PNG")
    found = predict(model, [doc], req.shading, noise)[0]
    values = {k: doc.words[j].text if j is not None else None for k, (j, _) in found.items()}
    failed = arithmetic(values)
    without = {}
    if model is not None:
        for part in model.use:
            without[part] = propose(model, [doc], req.shading, noise, drop=(part,))[0]
    fields = []
    threshold = CARD["results"][req.model]["threshold"]
    for name in FIELDS:
        j, p = found[name]
        word = doc.words[j] if j is not None else None
        value, box = values[name], None if word is None else [word.x, word.y, word.w, word.h]
        if word is not None and name in ("borrower", "employer"):
            run = whole_name(doc, j)
            value, box = " ".join(w.text for w in run), [run[0].x, run[0].y, run[-1].x + run[-1].w - run[0].x, run[0].h]
        reason = failed.get(name) or ("model is not confident enough" if word is None or p < threshold else "")
        fields.append({
            "field": name,
            "name": NAMES[name],
            "value": value,
            "confidence": None if model is None else round(p, 4),
            "box": box,
            "to_person": reason,
            "correct": word is not None and word.label == LABELS.index(name),
            "relies_on": [part for part, other in without.items() if other[name][0] != j],
        })
    return {"image": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), "size": [W, H], "fields": fields}


@app.post("/api/gate")
def release(req: Compare):
    for key in (req.candidate, req.production):
        check_model(key)
    return gate(CARD["results"][req.candidate], CARD["results"][req.production])


@app.post("/api/rerun")
def rerun(req: Rerun):
    """Score one approach now on 40 pages nobody has seen, clean and with the shading lost."""
    model = check_model(req.model)
    docs = [make_doc(10_000_000 + req.seed * 100 + i) for i in range(40)]
    threshold = CARD["results"][req.model]["threshold"]
    return {name: score(docs, predict(model, docs, shading=ok), threshold) for name, ok in (("clean", True), ("shading_lost", False))}
