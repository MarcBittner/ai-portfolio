from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from strawberry.fastapi import GraphQLRouter

from . import feeds, pipeline, scale
from .gql import schema
from .state import store

app = FastAPI(title="rent-feed-normalizer")
app.include_router(GraphQLRouter(schema), prefix="/graphql")
STATIC = Path(__file__).parent / "static"

EXAMPLE = "{ properties { code name unitsTotal occupancy avgRent units(status: \"vacant\") { unit bedrooms rent asOf source } } runs(limit: 5) { id feed read inserted updated unchanged stale rejected } }"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/feeds")
def list_feeds():
    return {
        "feeds": [{"id": k, **v, "raw": feeds.raw_text(k)} for k, v in feeds.FEEDS.items()],
        "example_query": EXAMPLE,
    }


@app.post("/api/ingest/{feed}")
def ingest(feed: str):
    if feed not in feeds.FEEDS:
        raise HTTPException(404, "unknown feed")
    return pipeline.run(store, feed)


@app.post("/api/reset")
def reset():
    with store.lock:
        for t in ("rejects", "runs", "units"):
            store.conn.execute(f"DELETE FROM {t}")
        store.conn.commit()
    return {"ok": True}


@app.get("/api/rejects")
def rejects():
    return store.q("SELECT * FROM rejects ORDER BY id DESC LIMIT 100")


@app.post("/api/scale/seed")
def scale_seed(rows: int = 200_000):
    return {"rows_in_table": scale.seed(store, rows)}


@app.get("/api/scale/query")
def scale_query(indexed: bool = True):
    return scale.query(store, indexed)
