"""FastAPI service: lakehouse pipeline report, reviewed SQL, recommendations, offline evaluation, vector search, tool-using agent."""

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse

from plakehouse import __version__, agent, data, lakehouse, recommend

STATIC = Path(__file__).parent / "static"


@lru_cache(maxsize=2)
def _lake(batches: int):
    return lakehouse.build(batches)


def create_app() -> FastAPI:
    app = FastAPI(title="personalization-lakehouse-rag-studio", version=__version__)

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/pipeline")
    def pipeline(batches: int = 2):
        return _lake(max(1, min(batches, 2)))[1]

    @app.get("/api/members")
    def members():
        return {"members": ["U001", "U002", "U003", "U004", "U041"], "note": "U041 is a new member with no events"}

    @app.get("/api/recommend")
    def rec(user: str = "U001", mode: str = "hybrid", batches: int = 2):
        mode = mode if mode in ("hybrid", "popularity") else "hybrid"
        return recommend.Model(_lake(max(1, min(batches, 2)))[0]).recommend(user[:8], 5, mode)

    @app.get("/api/eval")
    def evaluate():
        return recommend.evaluate()

    @app.get("/api/sql")
    def sql(q: str):
        return lakehouse.ask(_lake(2)[0], q[:200])

    @app.get("/api/questions")
    def questions():
        return [q["ask"] for q in lakehouse.QUESTIONS]

    @app.get("/api/search")
    def search(q: str):
        return {"query": q[:200], "index": {"documents": len(data.DOCS), "dimensions": 1024, "kind": "hashed bag-of-words, exact scan"},
                "hits": agent.INDEX.search(q[:200])}

    @app.post("/api/ask")
    def ask(request: Request, q: str, user: str = "U001"):
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
        return agent.ask(_lake(2)[0], q[:300], user[:8], visitor.split(",")[0].strip())

    return app


app = create_app()
