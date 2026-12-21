"""Taxonomy index: every category is embedded as a vector and stored in a DuckDB table; a product is mapped by
nearest-neighbour search over that table. The embedding is a deterministic hashed word + character-trigram vector,
so the index builds in milliseconds with no model download and the same input always gives the same answer."""

from __future__ import annotations

import hashlib
import math
import re
import threading

import duckdb

from .data import TAXONOMY

DIMS = 512
MIN_SCORE = 0.30
MIN_MARGIN = 0.08

TERMS = {
    "499": "backpack daypack rucksack pack hip belt trekking bag litres",
    "500": "tent tarp shelter sleeps poles three-season bivy",
    "501": "sleeping bag down quilt fill rating mummy",
    "502": "camp stove burner canister lantern cooking boil",
    "503": "jacket shell fleece coat waterproof rain pants trousers parka",
    "504": "boot hiking boots shoes leather sole scrambling approach",
    "505": "water bottle flask mug insulated steel hydration",
    "506": "trekking poles hiking sticks carbon collapsible",
    "507": "headlamp flashlight torch lumens rechargeable light",
    "508": "climbing harness rope carabiner helmet belay",
    "509": "running shoes trainers jogging cushioning",
    "510": "base layer thermal merino long underwear",
    "511": "gloves mittens beanie hat winter warm",
    "512": "sunglasses polarized lens frames uv",
    "513": "laptop notebook computer ultrabook processor ram",
    "514": "smartphone phone mobile handset unlocked",
    "515": "headphones earbuds wireless noise cancelling audio",
    "516": "coffee maker espresso machine grinder brew",
    "517": "cookware pan skillet pot nonstick stainless",
    "518": "sofa couch sectional loveseat upholstery",
    "519": "desk office chair ergonomic standing",
    "520": "yoga mat fitness dumbbell resistance bands exercise",
    "521": "bicycle bike cycling mtb frame gears",
    "522": "dog food pet treats kibble puppy",
    "523": "skincare moisturizer serum cleanser sunscreen",
    "524": "board game puzzle toy kids building blocks",
    "525": "wrist watch smartwatch analog strap",
}
EXTRA = {
    "506": "Sporting Goods > Outdoor Recreation > Camping & Hiking > Trekking Poles",
    "507": "Hardware > Lighting > Flashlights & Headlamps",
    "508": "Sporting Goods > Outdoor Recreation > Climbing > Harnesses & Protection",
    "509": "Apparel & Accessories > Shoes > Running Shoes",
    "510": "Apparel & Accessories > Clothing > Base Layers",
    "511": "Apparel & Accessories > Clothing Accessories > Gloves & Hats",
    "512": "Apparel & Accessories > Clothing Accessories > Sunglasses",
    "513": "Electronics > Computers > Laptops",
    "514": "Electronics > Communications > Smartphones",
    "515": "Electronics > Audio > Headphones",
    "516": "Home & Garden > Kitchen > Coffee Makers",
    "517": "Home & Garden > Kitchen > Cookware",
    "518": "Furniture > Living Room > Sofas",
    "519": "Furniture > Office > Desks & Chairs",
    "520": "Sporting Goods > Exercise & Fitness > Fitness Equipment",
    "521": "Sporting Goods > Cycling > Bicycles",
    "522": "Animals & Pet Supplies > Pet Food",
    "523": "Health & Beauty > Personal Care > Skin Care",
    "524": "Toys & Games > Games & Puzzles",
    "525": "Apparel & Accessories > Jewelry > Watches",
}
TAXONOMY.update(EXTRA)

_TOKEN = re.compile(r"[a-z0-9]+")


def _bucket(token: str) -> tuple[int, float]:
    n = int.from_bytes(hashlib.blake2b(token.encode(), digest_size=4).digest(), "big")
    return n % DIMS, 1.0 if (n >> 20) & 1 else -1.0


def embed(text: str) -> list[float]:
    feats: dict[str, float] = {}
    for w in _TOKEN.findall(text.lower()):
        feats["w:" + w] = feats.get("w:" + w, 0.0) + 1.0
        padded = f"^{w}$"
        for i in range(len(padded) - 2):
            key = "c:" + padded[i:i + 3]
            feats[key] = feats.get(key, 0.0) + 0.35
    vec = [0.0] * DIMS
    for f, c in feats.items():
        i, s = _bucket(f)
        vec[i] += s * (1.0 + math.log(c) if c >= 1 else c)
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def category_docs(cid: str) -> list[str]:
    """One vector per facet: the full path plus text, the leaf name, and each keyword. A product scores against its best facet."""
    leaf = TAXONOMY[cid].split(" > ")[-1]
    return [TAXONOMY[cid].replace(">", " ") + " " + TERMS.get(cid, ""), leaf, *TERMS.get(cid, "").split()]


NOISE = {"weight", "volume", "rating", "sleeps", "fill", "new", "best", "for", "the", "and", "with", "of", "in", "a", "g", "l", "kg", "ml", "usd"}


def query_text(*parts: str, drop: str = "") -> str:
    skip = set(_TOKEN.findall(drop.lower())) | NOISE
    return " ".join(w for p in parts for w in _TOKEN.findall(p.lower()) if w not in skip and not w.isdigit())


def build(db: duckdb.DuckDBPyConnection) -> int:
    db.execute(f"CREATE TABLE taxonomy_vec (id VARCHAR, path VARCHAR, facet VARCHAR, vec FLOAT[{DIMS}])")
    rows = [[cid, path, d, embed(d)] for cid, path in TAXONOMY.items() for d in category_docs(cid)]
    db.executemany("INSERT INTO taxonomy_vec VALUES (?,?,?,?)", rows)
    return len(rows)


def search(db: duckdb.DuckDBPyConnection, text: str, k: int = 3) -> list[dict]:
    rows = db.execute(
        f"SELECT id, any_value(path), max(list_cosine_similarity(vec, ?::FLOAT[{DIMS}])) AS s FROM taxonomy_vec GROUP BY id ORDER BY s DESC, id LIMIT ?",
        [embed(text), k]).fetchall()
    return [{"id": i, "path": p, "score": round(float(s), 3)} for i, p, s in rows]


def confident(hits: list[dict]) -> bool:
    if not hits or hits[0]["score"] < MIN_SCORE:
        return False
    return len(hits) < 2 or hits[0]["score"] - hits[1]["score"] >= MIN_MARGIN


_lock = threading.Lock()
_shared: duckdb.DuckDBPyConnection | None = None


def shared_search(text: str, k: int = 5) -> list[dict]:
    global _shared
    with _lock:
        if _shared is None:
            _shared = duckdb.connect(":memory:")
            build(_shared)
        return search(_shared, text, k)
