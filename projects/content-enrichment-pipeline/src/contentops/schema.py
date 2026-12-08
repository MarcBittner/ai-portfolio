"""The content model: one document type, declared as data so it can be exported and reused."""

from __future__ import annotations

import re

CATEGORIES = ["product-launch", "how-to", "sustainability", "company-news", "care-guide"]
VOCAB = ["waterproof", "insulation", "hiking", "camping", "repair", "recycling", "sizing", "winter", "footwear", "packs"]
SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

ARTICLE = {
    "name": "article",
    "fields": [
        {"name": "title", "type": "string", "required": True, "max": 90},
        {"name": "slug", "type": "slug", "required": True},
        {"name": "category", "type": "enum", "required": True, "values": CATEGORIES},
        {"name": "body", "type": "text", "required": True, "min": 40},
        {"name": "tags", "type": "tags", "vocabulary": VOCAB, "max": 5, "publishRequired": True},
        {"name": "summary", "type": "string", "max": 240, "publishRequired": True},
        {"name": "seoTitle", "type": "string", "max": 60, "publishRequired": True},
    ],
}
FIELDS = {f["name"]: f for f in ARTICLE["fields"]}
ENRICHED = ("tags", "summary", "seoTitle")


def validate(doc: dict) -> list[str]:
    errs: list[str] = []
    for name in doc:
        if name not in FIELDS:
            errs.append(f"{name}: not in the schema")
    for f in ARTICLE["fields"]:
        v = doc.get(f["name"])
        n = f["name"]
        if v in (None, "", []):
            if f.get("required"):
                errs.append(f"{n}: required")
            continue
        if f["type"] in ("string", "text", "slug", "enum") and not isinstance(v, str):
            errs.append(f"{n}: must be text")
            continue
        if f["type"] == "tags":
            if not isinstance(v, list) or not all(isinstance(t, str) for t in v):
                errs.append(f"{n}: must be a list")
                continue
            errs += [f"{n}: '{t}' is not in the vocabulary" for t in v if t not in VOCAB]
            if len(v) > f["max"]:
                errs.append(f"{n}: at most {f['max']}")
            continue
        if "max" in f and len(v) > f["max"]:
            errs.append(f"{n}: {len(v)} characters, limit {f['max']}")
        if "min" in f and len(v) < f["min"]:
            errs.append(f"{n}: {len(v)} characters, minimum {f['min']}")
        if f["type"] == "enum" and v not in f["values"]:
            errs.append(f"{n}: must be one of {', '.join(f['values'])}")
        if f["type"] == "slug" and not SLUG.match(v):
            errs.append(f"{n}: lowercase words joined by hyphens")
    return errs


def missing_for_publish(doc: dict) -> list[str]:
    return [f["name"] for f in ARTICLE["fields"] if f.get("publishRequired") and not doc.get(f["name"])]
