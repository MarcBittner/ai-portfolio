import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evalrun, gateway, risk, terms
from .ask import ask, verify
from .ingest import DATA, corpus

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    # OCR and model fitting happen once, off the request path, so /health answers at once.
    threading.Thread(target=lambda: (corpus(), risk.fitted()), daemon=True).start()
    yield


app = FastAPI(title="interconnect-terms-rag", lifespan=lifespan)


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


class Claim(BaseModel):
    question: str = Field(max_length=300)
    answer: str = Field(max_length=300)
    quote: str = Field(max_length=600)
    doc: str
    page: int


class Correction(BaseModel):
    key: str
    value: str = Field(min_length=1, max_length=40)


class EvalRequest(BaseModel):
    variant: Literal["shipped", "drafts", "no_amendments", "no_ocr"] = "shipped"
    corrections: list[Correction] = Field(default_factory=list, max_length=20)


class Project(BaseModel):
    capacity_mw: float = Field(150, ge=5, le=1000)
    upgrade_cost_per_mw_k: float = Field(34, ge=0, le=1000)
    restudies: int = Field(1, ge=0, le=6)
    queue_age_years: float = Field(3.5, ge=0, le=15)
    long_lead_transformer: bool = True
    use_scanned_amendment: bool = True


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "gateway": gateway.configured()}


@app.get("/api/overview")
def overview():
    pages = corpus()
    return {"documents": terms.catalog(pages), "terms": [terms.resolve(pages, t.key) for t in terms.TERMS],
            "benchmarks": [risk.benchmark(k, float(terms.resolve(pages, k)["value"])) for k in risk.MARKET]}


@app.get("/api/page/{doc}/{number}")
def page(doc: str, number: int):
    for p in corpus():
        if (p.doc, p.number) == (doc, number):
            return {"doc": doc, "page": number, "text": p.text, "ocr": p.ocr, "image": (DATA / f"{doc}.jpg").exists()}
    raise HTTPException(404, "no such page")


@app.get("/pdf/{doc}")
def pdf(doc: str, image: bool = False):
    if doc not in {p.doc for p in corpus()}:
        raise HTTPException(404, "no such document")
    path = DATA / f"{doc}.{'jpg' if image else 'pdf'}"
    if not path.exists():
        raise HTTPException(404, "no such file")
    return FileResponse(path, media_type="image/jpeg" if image else "application/pdf")


@app.post("/api/ask")
def api_ask(q: Question, request: Request):
    return ask(corpus(), q.question, visitor(request))


@app.post("/api/verify")
def api_verify(c: Claim):
    pages = corpus()
    shown = [p for p in pages if (p.doc, p.number) == (c.doc, c.page)]
    checks = verify(pages, c.question, {"answer": c.answer, "quote": c.quote, "source": "S1"}, shown)
    return {"checks": checks, "status": "answered" if all(x["ok"] for x in checks) else "blocked"}


@app.post("/api/eval")
def api_eval(req: EvalRequest):
    pages = corpus()
    extra = []
    for i, c in enumerate(req.corrections, 1):
        if c.key not in terms.BY_KEY:
            raise HTTPException(422, "unknown term")
        extra.append({"id": f"expert{i}", "class": "expert", "key": c.key,
                      "q": f"Reviewer correction: {terms.BY_KEY[c.key].label}", "expected": c.value.strip()})
    return {**evalrun.run(pages, req.variant, extra), "retrieval": evalrun.retrieval(pages)}


@app.post("/api/risk")
def api_risk(p: Project):
    pages = corpus()
    rules = terms.Rules(read_scans=p.use_scanned_amendment)
    val = {k: terms.resolve(pages, k, rules) for k in ("ic_cod", "guaranteed_cod", "outside_date", "delay_damages")}
    result = risk.assess(val["ic_cod"]["value"], val["guaranteed_cod"]["value"], val["outside_date"]["value"],
                         float(val["delay_damages"]["value"]),
                         [p.capacity_mw, p.upgrade_cost_per_mw_k, p.restudies, p.queue_age_years, int(p.long_lead_transformer)])
    return {**result, "inputs": {k: {"value": v["value"], "doc": v["citation"]["doc"], "page": v["citation"]["page"]}
                                 for k, v in val.items()}}
