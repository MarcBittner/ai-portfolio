from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from .checks import STAGES, check_sentence, diagnose
from .data import NOTES, QUESTIONS, SAMPLES
from .pipeline import CHOICES, DEFAULTS, FIXED, lookup, run, sentences

app = FastAPI(title="Wrong answer tracer", docs_url=None, redoc_url=None)
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lookup: str = DEFAULTS["lookup"]
    chunk: str = DEFAULTS["chunk"]
    k: int = DEFAULTS["k"]
    reviewed_only: bool = DEFAULTS["reviewed_only"]
    prompt: str = DEFAULTS["prompt"]
    shorten: bool = DEFAULTS["shorten"]

    def checked(self):
        cfg = self.model_dump()
        for name, value in cfg.items():
            if value not in CHOICES[name]:
                raise HTTPException(422, f"{name} must be one of {list(CHOICES[name])}")
        return cfg


class TraceIn(BaseModel):
    question: str
    config: Config = Field(default_factory=Config)


class CompareIn(BaseModel):
    before: Config = Field(default_factory=Config)
    after: Config


class SentenceIn(BaseModel):
    text: str = Field(min_length=1, max_length=400)


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"questions": [{"id": q["id"], "q": q["q"]} for q in QUESTIONS], "defaults": DEFAULTS, "fixed": FIXED,
            "notes": NOTES, "samples": SAMPLES}


@app.post("/api/trace")
def trace(body: TraceIn):
    question = next((q for q in QUESTIONS if q["id"] == body.question), None)
    if not question:
        raise HTTPException(422, "question must be one of " + ", ".join(q["id"] for q in QUESTIONS))
    result = run(question, body.config.checked())
    return {**result, **diagnose(question, result), "gold": question["gold"]}


def score(cfg):
    rows = {}
    for q in QUESTIONS:
        found = diagnose(q, run(q, cfg))
        rows[q["id"]] = {s: sum(f["stage"] == s for f in found["faults"]) for s in STAGES}
    return rows


@app.post("/api/compare")
def compare(body: CompareIn):
    before, after = score(body.before.checked()), score(body.after.checked())
    rows = []
    for q in QUESTIONS:
        a, b = sum(before[q["id"]].values()), sum(after[q["id"]].values())
        new = [s for s in STAGES if after[q["id"]][s] > before[q["id"]][s]]
        verdict = "worse" if b > a or (new and b >= a) else "better" if b < a else "same"
        rows.append({"id": q["id"], "q": q["q"], "before": a, "after": b, "new_in": new, "verdict": verdict})
    totals = {s: [sum(r[s] for r in before.values()), sum(r[s] for r in after.values())] for s in STAGES}
    worse = sum(r["verdict"] == "worse" for r in rows)
    better = sum(r["verdict"] == "better" for r in rows)
    ship = "do not ship" if worse else "ship" if better else "no change"
    return {"rows": rows, "totals": totals, "better": better, "worse": worse, "decision": ship}


@app.post("/api/sentence")
def sentence(body: SentenceIn):
    """A visitor's own sentence, against reviewed notes only and the latest sample."""
    refs = [r for r, s in sentences().items() if s["reviewed"]]
    source, problems = check_sentence(body.text.strip(), refs, lookup({"lookup": "latest"}))
    if "no retrieved passage says this" in problems:
        problems = ["no reviewed note says this"]
    return {"source": source, "passage": sentences().get(source, {}).get("text"), "problems": problems}
