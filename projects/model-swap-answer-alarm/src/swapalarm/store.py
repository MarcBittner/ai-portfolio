"""Reads the saved OTLP/JSON into SQLite. The other model's calls go into a database of their own."""

import gzip
import json
import sqlite3
import zlib
from pathlib import Path

DATA = Path(__file__).parent / "data"
DAY_START = 1_773_122_400 * 10**9  # 06:00 on the made-up Tuesday

COLUMNS = ("number", "t", "kind", "model", "question", "paper_title", "paper", "answer", "finish", "error",
           "tokens_in", "tokens_out", "seconds", "wrong", "why", "score_missing", "score_in", "score_out", "draw")


def draw(number: int) -> int:
    """0..19, fixed per request. "1 in 10" scores the requests that draw below 2."""
    return zlib.crc32(str(number).encode()) % 20


def attributes(part: dict) -> dict:
    out = {}
    for item in part.get("attributes", []):
        value = item["value"]
        if "arrayValue" in value:
            out[item["key"]] = [v["stringValue"] for v in value["arrayValue"]["values"]]
        elif "intValue" in value:
            out[item["key"]] = int(value["intValue"])
        else:
            out[item["key"]] = next(iter(value.values()))
    return out


def spans_of(line: str) -> list[dict]:
    return [span for r in json.loads(line)["resourceSpans"] for s in r["scopeSpans"] for span in s["spans"]]


def seconds_between(span: dict) -> float:
    return (int(span["endTimeUnixNano"]) - int(span["startTimeUnixNano"])) / 1e9


def call_row(span: dict) -> dict:
    """The columns that come from a model span and the verdict event on it."""
    a = attributes(span)
    event = next((attributes(e) for e in span.get("events", []) if e["name"] == "gen_ai.evaluation.result"), {})
    label = event.get("gen_ai.evaluation.score.label")
    return {
        "model": a["gen_ai.request.model"],
        "answer": a.get("support.answer.text"),
        "finish": (a.get("gen_ai.response.finish_reasons") or [None])[0],
        "error": a.get("error.type"),
        "tokens_in": a.get("gen_ai.usage.input_tokens"),
        "tokens_out": a.get("gen_ai.usage.output_tokens"),
        "seconds": seconds_between(span),
        "wrong": None if label is None else int(label == "fail"),
        "why": event.get("gen_ai.evaluation.explanation"),
        "score_missing": int(event.get("error.type") == "timeout"),
        "score_in": event.get("support.scorer.input_tokens"),
        "score_out": event.get("support.scorer.output_tokens"),
    }


def database() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute(f"CREATE TABLE served ({', '.join(COLUMNS)}, PRIMARY KEY (number))")
    db.execute("CREATE TABLE checks (t, item, moved, score_in, score_out)")
    db.execute("CREATE TABLE raw (number PRIMARY KEY, line BLOB)")
    return db


def insert(db: sqlite3.Connection, row: dict) -> None:
    db.execute(f"INSERT INTO served VALUES ({','.join('?' * len(COLUMNS))})", [row[c] for c in COLUMNS])


def load() -> sqlite3.Connection:
    db = database()
    with gzip.open(DATA / "day.otlp.jsonl.gz", "rt") as file:
        for line in file:
            spans = {s["name"].split()[0]: s for s in spans_of(line)}
            if "scorer" in spans:
                span = spans["scorer"]
                t = (int(span["startTimeUnixNano"]) - DAY_START) // 10**9
                for event in span["events"]:
                    a = attributes(event)
                    moved = a["gen_ai.evaluation.score.label"] != a["support.check.known_label"]
                    db.execute("INSERT INTO checks VALUES (?,?,?,?,?)", (
                        t, a["support.check.item"], moved, a["support.scorer.input_tokens"], a["support.scorer.output_tokens"]))
                continue
            root, search = spans["support.request"], spans["retrieval"]
            about, found = attributes(root), attributes(search)
            number = about["support.request.number"]
            row = call_row(spans["chat"]) | {
                "number": number,
                "t": (int(root["startTimeUnixNano"]) - DAY_START) // 10**9,
                "kind": about["support.question.kind"],
                "question": about["support.question.text"],
                "paper_title": found["support.paper.title"],
                "paper": found["support.paper.text"],
                "draw": draw(number),
            }
            insert(db, row)
            db.execute("INSERT INTO raw VALUES (?,?)", (number, zlib.compress(line.encode())))
    return db


def load_other_model(db: sqlite3.Connection) -> dict:
    """The old model's calls for the requests after the change, by trace id. Not for the alarm."""
    traces = {}
    for (number, line) in db.execute("SELECT number, line FROM raw"):
        traces[spans_of(zlib.decompress(line).decode())[0]["traceId"]] = number
    calls = {}
    with gzip.open(DATA / "old_model.otlp.jsonl.gz", "rt") as file:
        for line in file:
            span = spans_of(line)[0]
            calls[traces[span["traceId"]]] = call_row(span)
    return calls
