from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, PlainTextResponse

from . import engine

app = FastAPI(title="AI spend decision desk")
INDEX = Path(__file__).parent / "static" / "index.html"

Budget = Query(2400, ge=0, le=20000)
Confidence = Query(70, ge=10, le=100)
Bar = Query(2, ge=1, le=4)


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"ok": True, "initiatives": len(engine.evaluate(2400, 70, 2)["decisions"])}


@app.get("/api/portfolio")
def portfolio(budget_k: int = Budget, confidence: int = Confidence, bar: int = Bar):
    return engine.evaluate(budget_k, confidence, bar)


@app.get("/api/memo", response_class=PlainTextResponse)
def memo(budget_k: int = Budget, confidence: int = Confidence, bar: int = Bar):
    return engine.memo(engine.evaluate(budget_k, confidence, bar))
