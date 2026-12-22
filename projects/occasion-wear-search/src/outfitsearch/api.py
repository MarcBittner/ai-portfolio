from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import evaluate, stylist
from .catalog import SHOPPERS, STORES, load_items
from .embed import Embedder
from .intent import expand, parse, search_phrase
from .search import Index, Settings

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="occasion-wear-search")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@lru_cache(maxsize=1)
def index() -> Index:
    return Index(load_items(), Embedder())


class Ranking(BaseModel):
    meaning: float = Field(0.6, ge=0, le=1)
    taste: float = Field(0.25, ge=0, le=1)
    diversity: float = Field(0.2, ge=0, le=1)
    boost: float = Field(0.0, ge=0, le=1)
    boost_store: str = "Marigold Market"

    def settings(self) -> Settings:
        return Settings(**self.model_dump(include=set(Settings.__dataclass_fields__)))


class SearchRequest(Ranking):
    query: str = Field(min_length=2, max_length=200)
    followups: list[str] = Field(default_factory=list, max_length=8)
    shopper: str = "none"
    shown_prices: list[int] = Field(default_factory=list, max_length=12)


class NoteRequest(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    ids: list[str] = Field(min_length=1, max_length=6)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "items": len(index().items)}


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/options")
def options() -> dict:
    return {"shoppers": [{"id": k, "name": v["name"]} for k, v in SHOPPERS.items()], "stores": STORES,
            "items": len(index().items)}


@app.post("/api/search")
def search(body: SearchRequest) -> dict:
    catalog = index()
    history = SHOPPERS.get(body.shopper, SHOPPERS["none"])["history"]
    intent = parse(body.query, body.followups, body.shown_prices)
    results = catalog.search(intent, body.settings(), history)
    return {
        "intent": {"category": intent.category, "max_price": intent.max_price, "color": intent.color,
                   "excluded": intent.excluded, "added": intent.notes, "followups": intent.followups, "also": expand(search_phrase(intent))},
        "results": results,
        "look": catalog.complete_the_look(results[0], intent, history) if results else [],
        "history": [catalog.items[catalog.by_id[h]].title for h in history],
    }


@app.post("/api/note")
def note(body: NoteRequest) -> dict:
    catalog = index()
    shown = [catalog.items[catalog.by_id[i]] for i in body.ids if i in catalog.by_id]
    if not shown:
        return {"text": "No items to write about.", "source": "", "rejected": []}
    rows = [{"title": i.title, "brand": i.brand, "price": i.price, "description": i.description} for i in shown]
    return stylist.note(body.query, rows, [i.title for i in catalog.items])


@app.post("/api/evaluate")
def run_evaluation(body: Ranking) -> dict:
    return evaluate.report(index(), body.settings())
