"""The page and what it reads. Nothing a visitor sends is kept."""

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from . import check, record
from .engine import TODAY, Shop
from .explain import explain, pair

app = FastAPI(title="Which search would meaning spoil?", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
shop = Shop.load()
marked = check.labels()
WORDS = {"exact": "right", "substitute": "near enough", "complement": "goes with it",
         "irrelevant": "wrong", None: "not labelled yet"}


@lru_cache(maxsize=11)
def checked(meaning):
    return check.run(shop, {"meaning": meaning}, marked)


def safe_steps():
    return [w for w in range(10, 101, 10) if checked(w)["result"] == "release"]


def lists(r, labels, typed_labels):
    out = {}
    for name in ("keyword", "meaning", "both"):
        rows = []
        for pid in r[name]:
            row = {"name": shop.products[pid]["name"],
                   "label": WORDS[labels.get(pid)] if typed_labels else None}
            if name == "both":
                row["keyword"] = (1 - r["weight"]) * r["norm"]["keyword"].get(pid, 0.0)
                row["meaning"] = r["weight"] * r["norm"]["meaning"].get(pid, 0.0)
            rows.append(row)
        out[name] = rows
    return out


def opened(query, meaning, search_id):
    labels = marked.get(search_id, {})
    r = shop.rank(query, {"meaning": meaning})
    old = shop.rank(query, TODAY)["both"]
    chosen = pair(old, r["both"], labels)
    if chosen:
        why = explain(shop, r, *chosen)
    elif not r["both"]:
        why = {"sentence": "No product matches any of these words.", "parts": []}
    elif old == r["both"]:
        why = {"sentence": "The first five products are the same as today's, in the same order.", "parts": []}
    else:
        why = {"sentence": "No product moved above another; the first five differ only at the end.", "parts": []}
    return {"query": query, "why": why, "lists": lists(r, labels, search_id is not None)}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/check")
def run_check(meaning: int = Query(50, ge=0, le=100, multiple_of=10)):
    result = checked(meaning)
    top = check.worst(result["rows"])
    names = {p: shop.products[p]["name"] for p in top["unlabelled"]}
    return {
        **{k: result[k] for k in ("result", "before", "after", "change", "worse", "better", "unknown")},
        "searches": len(result["rows"]),
        "meaning": meaning,
        "safe_steps": safe_steps(),
        "worse_searches": [r["query"] for r in result["rows"] if r["verdict"] == "worse"],
        "open": {**opened(top["query"], meaning, top["id"]),
                 **{k: top[k] for k in ("verdict", "low", "high")},
                 "unlabelled": list(names.values())},
    }


@app.get("/api/search")
def search(q: str = Query(min_length=1, max_length=80), meaning: int = Query(50, ge=0, le=100, multiple_of=10)):
    typed = " ".join(q.lower().split())
    if not typed:
        raise HTTPException(422, "Type a search.")
    known = next((s for s in shop.searches if s["query"] == typed), None)
    if not known:
        return {**opened(typed, meaning, None), "labelled": False}
    row = next(r for r in checked(meaning)["rows"] if r["id"] == known["id"])
    return {**opened(typed, meaning, known["id"]), "labelled": True,
            **{k: row[k] for k in ("verdict", "low", "high")},
            "unlabelled": [shop.products[p]["name"] for p in row["unlabelled"]]}


@lru_cache(maxsize=1)
def recorded():
    return record.run(shop)


@app.get("/api/record")
def check_record():
    return recorded()
