import csv
import io
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import ai, core, rules

app = FastAPI(title="Product master desk")
STATIC = Path(__file__).parent / "static"
LOCK = threading.Lock()
STATE: dict = {}
last_eval = [0.0]


def reset_state() -> None:
    STATE.update(decisions={}, categories={}, suggestions={}, fills={})


reset_state()


class Decision(BaseModel):
    pair: str
    same: bool


class ItemRef(BaseModel):
    golden_id: str


class Category(ItemRef):
    category: str


class Fill(ItemRef):
    field: str
    value: str = Field(min_length=1, max_length=40)


def snapshot() -> dict:
    with LOCK:
        return core.build(STATE)


def find_item(golden_id: str) -> dict:
    item = next((i for i in snapshot()["items"] if i["golden_id"] == golden_id), None)
    if not item:
        raise HTTPException(404, "No such golden item")
    return item


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return snapshot()


@app.post("/api/match")
def match(d: Decision):
    if d.pair not in {q["pair"] for q in snapshot()["queue"]}:
        raise HTTPException(409, "That pair is not waiting for review")
    with LOCK:
        STATE["decisions"][d.pair] = d.same
    return snapshot()


@app.post("/api/suggest")
def suggest(ref: ItemRef, request: Request):
    item = find_item(ref.golden_id)
    result = ai.suggest([s["description"] for s in item["sources"]],
                        request.headers.get("x-forwarded-for", "visitor").split(",")[0])
    with LOCK:
        STATE["suggestions"][item["sources"][0]["sku"]] = result
    return snapshot()


@app.post("/api/category")
def set_category(c: Category):
    item = find_item(c.golden_id)
    if c.category not in rules.TAXONOMY:
        raise HTTPException(422, "Category is not in the taxonomy")
    sku = item["sources"][0]["sku"]
    with LOCK:
        STATE["categories"][sku] = c.category
        suggestion = STATE["suggestions"].get(sku)
        if suggestion and suggestion["category"] == c.category:
            for field, value in suggestion["attributes"].items():
                if field not in item["fields"]:
                    STATE["fills"].setdefault(sku, {})[field] = value
    return snapshot()


@app.post("/api/fill")
def fill(f: Fill):
    item = find_item(f.golden_id)
    if f.field not in item["missing"]:
        raise HTTPException(409, "That field is not missing")
    with LOCK:
        STATE["fills"].setdefault(item["sources"][0]["sku"], {})[f.field] = f.value.strip()
    return snapshot()


@app.get("/api/lookup")
def lookup(q: str = ""):
    with LOCK:
        return core.lookup(STATE, q)


@app.post("/api/eval")
def evaluate(request: Request):
    # The model runs on a small shared machine.
    if time.monotonic() - last_eval[0] < 10:
        raise HTTPException(429, "The evaluation ran a moment ago. Try again in a few seconds.")
    last_eval[0] = time.monotonic()
    return ai.evaluate(request.headers.get("x-forwarded-for", "visitor").split(",")[0])


@app.get("/api/xref.csv", response_class=PlainTextResponse)
def xref():
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["golden_id", "feed", "source_sku", "manufacturer_part_number", "category"])
    for item in snapshot()["items"]:
        for s in item["sources"]:
            writer.writerow([item["golden_id"], s["feed"], s["sku"], s["mpn"], item["category"] or ""])
    return PlainTextResponse(out.getvalue(), media_type="text/csv")


@app.post("/api/reset")
def reset():
    with LOCK:
        reset_state()
    return snapshot()
