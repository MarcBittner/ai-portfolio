"""Drafts the OpenAPI files the cut needs: what the new service offers, and what the rest must offer to it."""
import re

import yaml

from .boundary import Boundary, Work


class Plain(yaml.SafeDumper):
    def ignore_aliases(self, data) -> bool:
        return True


TO_AGREE = "Type to be agreed."
KEY = {"$ref": "#/components/parameters/IdempotencyKey"}
PROBLEM = {"$ref": "#/components/responses/Problem"}


def slug(text: str) -> str:
    words = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", text.removesuffix("Job") + "-job" * text.endswith("Job"))
    return re.sub(r"[^a-z0-9]+", "-", words.lower()).strip("-") or "operation"


def record(columns: list[str]) -> dict:
    return {"type": "object", "properties": {c: {"description": TO_AGREE} for c in columns}}


def command(w: Work) -> dict:
    tables = {t: record(w.columns.get(t, [])) for t in w.remote}
    return {"post": {
        "operationId": slug(w.entry),
        "summary": f"Changes {', '.join(w.remote)} for {w.entry}" if w.remote else f"Confirms the decision of {w.entry}",
        "description": "Delivered at least once. A key that was already applied gets the first answer and changes nothing.",
        "parameters": [KEY],
        "requestBody": {"required": True, "content": {"application/json": {
            "schema": {"type": "object", "required": list(tables), "properties": tables}}}},
        "responses": {"200": {"description": "Applied now or earlier."}, "409": PROBLEM, "422": PROBLEM},
    }}


def reservation(w: Work) -> dict:
    return {"post": {
        "operationId": f"reserve-{slug(w.entry)}",
        "summary": f"Holds the row that {w.entry} decides on",
        "description": "Until the hold is confirmed or released, other changes to the row wait. "
                       "Before a hold expires, ask the caller whether the key was committed.",
        "parameters": [KEY],
        "requestBody": {"required": True, "content": {"application/json": {
            "schema": {"type": "object", "required": ["id"], "properties": {"id": {"description": TO_AGREE}}}}}},
        "responses": {"201": {"description": "Held. Returns the row as it is now."}, "409": PROBLEM},
    }}


def lookup(table: str, columns: list[str], many: bool, why: str) -> tuple[str, dict]:
    path = f"/{slug(table)}" if many else f"/{slug(table)}/{{id}}"
    where = ({"name": "ids", "in": "query", "required": True,
              "schema": {"type": "array", "minItems": 1, "maxItems": 100, "items": {"type": "string"}}}
             if many else {"name": "id", "in": "path", "required": True, "schema": {"type": "string"}})
    schema = record(columns)
    if many:
        schema = {"type": "array", "items": schema}
    return path, {"get": {
        "operationId": f"{'list' if many else 'get'}-{slug(table)}", "summary": f"Reads {table}", "description": why,
        "parameters": [where],
        "responses": {"200": {"description": "Found.", "content": {"application/json": {"schema": schema}}}, "404": PROBLEM},
    }}


def document(title: str, work: list[Work], provider_moves: bool, inside: set[str]) -> str:
    paths: dict[str, dict] = {}
    for w in work:
        if w.kind in ("shared", "command"):
            if w.design == "reserve":
                paths[f"/reservations/{slug(w.entry)}"] = reservation(w)
                paths["/reservations/{key}"] = {"delete": {
                    "operationId": "release-reservation", "summary": "Releases a hold that will not be confirmed",
                    "parameters": [{"name": "key", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {"204": {"description": "Released, or not held."}}}}
            paths[f"/operations/{slug(w.entry)}"] = command(w)
            continue
        many = w.kind in ("batch", "join")
        why = (f"Replaces a join in {w.entry}." if w.kind == "join" else
               f"Up to {w.per_request} reads in one request in the log. Agree on the lookup key.")
        for t in w.tables:
            if (t in inside) == provider_moves:
                path, item = lookup(t, w.columns.get(t, []), many, why)
                paths.setdefault(path, item)
    if not paths:
        return ""
    return yaml.dump({
        "openapi": "3.1.0",
        "info": {"title": title, "version": "0.1.0", "description": "Draft made from a statement log. "
                 "Field names come from the SQL. Types, lookup keys and access rules are still to be agreed."},
        "paths": paths,
        "components": {
            "parameters": {"IdempotencyKey": {
                "name": "Idempotency-Key", "in": "header", "required": True,
                "description": "The key of the caller's outbox row. The same key must have the same effect once.",
                "schema": {"type": "string", "minLength": 8, "maxLength": 128}}},
            "responses": {"Problem": {"description": "Refused. Nothing was changed.", "content": {
                "application/problem+json": {"schema": {"type": "object", "properties": {
                    "title": {"type": "string"}, "detail": {"type": "string"}}}}}}},
        },
    }, Dumper=Plain, sort_keys=False, width=110)


def contracts(b: Boundary) -> dict[str, str]:
    """A side that nobody calls gets no file."""
    drafts = {
        b.module: document(f"{b.module} service", [w for w in b.work if not w.caller_moves], True, b.inside),
        f"core-for-{b.module}": document(f"What the {b.module} service needs from the core",
                                         [w for w in b.work if w.caller_moves], False, b.inside),
    }
    return {k: v for k, v in drafts.items() if v}
