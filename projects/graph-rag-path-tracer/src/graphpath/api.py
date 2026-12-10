from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, graph, llm, retrieve

app = FastAPI(title="Graph RAG path tracer")
STATIC = Path(__file__).parent / "static"

SAMPLES = [
    {"label": "Two hops: which products depend on Orrin Electronics?", "q": "Which products depend on Orrin Electronics?"},
    {"label": "Two hops: which customers are exposed if the hydraulic seal kit is short?", "q": "Which customers are exposed if the hydraulic seal kit is short?"},
    {"label": "Three hops: which regions does the Irrigation Pump IP-40 depend on?", "q": "Which regions does the Irrigation Pump IP-40 depend on?"},
    {"label": "One hop: which components does Kestrel Alloys supply?", "q": "Which components does Kestrel Alloys supply?"},
]
BAD_QUERY = "MATCH (s:Supplier {name:'Kestrel Alloys'})-[:PART_OF]->(x:Product) RETURN x.name"


class AskIn(BaseModel):
    question: str = Field(max_length=300)
    use_model: bool = False


class QueryIn(BaseModel):
    query: str = Field(max_length=600)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": llm.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"samples": SAMPLES, "bad_query": BAD_QUERY, "schema": retrieve.SCHEMA_TEXT, "nodes": graph.NODES,
            "docs": len(graph.DOCS), "edges": len(graph.EDGES)}


@app.post("/api/ask")
def ask(body: AskIn, request: Request):
    return retrieve.ask(body.question, body.use_model, _visitor(request))


@app.post("/api/query")
def query(body: QueryIn):
    return retrieve.graph_answer("", use_model=False, query=body.query)


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
