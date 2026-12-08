"""FastAPI service: event ingest, incident search, model-drafted note."""

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from playback_triage import __version__, llm
from playback_triage.analysis import describe, find_incidents
from playback_triage.events import DEPLOYS, Store, generate

STATIC = Path(__file__).parent / "static"
MAX_BATCH = 500


class Batch(BaseModel):
    events: list[dict] = Field(max_length=MAX_BATCH)


@lru_cache(maxsize=1)
def seed_events() -> tuple[dict, ...]:
    return tuple(generate())


def create_app() -> FastAPI:
    store = Store()
    cache: dict[str, list[dict]] = {}
    app = FastAPI(title="playback-incident-triage", version=__version__)

    def incidents() -> list[dict]:
        key = str(len(store.rows))
        if key not in cache:
            cache.clear()
            cache[key] = find_incidents(list(store.rows.values()))
        return cache[key]

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__, "stored": len(store.rows)}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.post("/api/load-sample")
    def load_sample():
        seed = list(seed_events())
        results = [store.ingest(seed[i:i + MAX_BATCH]) for i in range(0, len(seed), MAX_BATCH)]
        return {"sent": len(seed), "added": sum(r["added"] for r in results), "stats": store.stats()}

    @app.post("/api/events")
    def ingest(batch: Batch):
        return {**store.ingest(batch.events), "stats": store.stats()}

    @app.get("/api/pipeline")
    def pipeline():
        return {"stats": store.stats(), "deploys": DEPLOYS}

    @app.get("/api/incidents")
    def list_incidents():
        return {"incidents": incidents(), "deploys": DEPLOYS}

    @app.post("/api/incidents/{inc_id}/note")
    def note(inc_id: str, request: Request):
        inc = next((i for i in incidents() if i["id"] == inc_id), None)
        if not inc:
            raise HTTPException(404, "no such incident")
        facts = describe(inc)
        visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
        out = llm.draft_note(facts, visitor.split(",")[0].strip())
        if out["text"] and not llm.on_topic(out["text"], facts):
            out = {**out, "text": "", "label": "The model's answer did not use the evidence and is not shown. "
                   + out["label"]}
        return {"incident": inc_id, "facts": facts, "model": out}

    return app


app = create_app()
