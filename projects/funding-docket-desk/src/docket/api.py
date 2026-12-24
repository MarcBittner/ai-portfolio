import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from psycopg.types.json import Json
from pydantic import BaseModel, Field

from . import db, reader, rules

app = FastAPI(title="Funding docket desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_DOCUMENTS = 200


class Incoming(BaseModel):
    file_id: str = Field(max_length=20)
    kind: Literal["payoff", "insurance", "tax"]
    body: str = Field(min_length=10, max_length=4000)


class Rules(BaseModel):
    payoff_buffer_days: int = Field(ge=0, le=60)
    insurance_days: int = Field(ge=0, le=365)
    max_cltv: int = Field(ge=40, le=100)


class Note(BaseModel):
    note: str = Field(min_length=3, max_length=200)


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0]


def log(c, file_id: str, message: str) -> None:
    c.execute("INSERT INTO events (file_id, message) VALUES (%s,%s)", (file_id, message))


def current_rules(c) -> dict:
    return c.execute("SELECT payoff_buffer_days, insurance_days, max_cltv FROM rules").fetchone()


def docket(c, in_force: dict) -> list[dict]:
    files = c.execute("SELECT * FROM files ORDER BY funding_date, id").fetchall()
    latest = {(d["file_id"], d["kind"]): d for d in c.execute(
        """SELECT DISTINCT ON (file_id, kind) id, file_id, kind, body, fields, read_by, proposed, accepted_note
           FROM documents WHERE NOT withdrawn ORDER BY file_id, kind, id DESC""").fetchall()}
    for f in files:
        conditions = []
        for kind, label in rules.KINDS.items():
            d = latest.get((f["id"], kind))
            item = {"kind": kind, "label": label, "status": "missing", "checks": [], "document": d}
            if d:
                item["checks"] = rules.checks(kind, d["fields"], f, in_force)
                if d["proposed"]:
                    item["checks"].append({"label": "Confirmed by a person", "ok": bool(d["accepted_note"]),
                                           "detail": "A model proposed these values, so someone has to confirm them",
                                           "problem": "Model reading needs a person to confirm"})
                passed = all(x["ok"] for x in item["checks"])
                item["status"] = "cleared" if passed else "accepted" if d["accepted_note"] else "review"
            conditions.append(item)
        f["conditions"] = conditions
        f["stage"] = rules.stage([x["status"] for x in conditions])
    return files


def view(c) -> dict:
    in_force = current_rules(c)
    files = docket(c, in_force)
    statuses = [x["status"] for f in files for x in f["conditions"]]
    return {
        "files": files,
        "rules": in_force,
        "waiting_mail": c.execute("SELECT count(*) AS n FROM inbox WHERE NOT handled").fetchone()["n"],
        "events": c.execute("SELECT id, file_id, message FROM events ORDER BY id DESC LIMIT 30").fetchall(),
        "replacements": db.replacements(date.today()),
        "totals": {"ready": sum(f["stage"] == "Ready to fund" for f in files),
                   "review": sum(f["stage"] == "Needs review" for f in files),
                   "waiting": sum(f["stage"] == "Waiting on documents" for f in files),
                   "auto": statuses.count("cleared"),
                   "received": sum(s != "missing" for s in statuses)},
    }


def take(c, doc: Incoming) -> int | None:
    """Stores the document once. A second delivery of the same text is ignored."""
    if not c.execute("SELECT 1 FROM files WHERE id = %s", (doc.file_id,)).fetchone():
        raise HTTPException(404, "No such file")
    if c.execute("SELECT count(*) AS n FROM documents").fetchone()["n"] >= MAX_DOCUMENTS:
        raise HTTPException(409, "The demo is full. Press Reset sample data.")
    digest = hashlib.sha256(" ".join(doc.body.split()).encode()).hexdigest()
    row = c.execute(
        """INSERT INTO documents (file_id, kind, body, content_hash) VALUES (%s,%s,%s,%s)
           ON CONFLICT (file_id, kind, content_hash) DO UPDATE SET withdrawn = false WHERE documents.withdrawn
           RETURNING id""", (doc.file_id, doc.kind, doc.body, digest)).fetchone()
    if not row:
        log(c, doc.file_id, f"{rules.KINDS[doc.kind]} delivered again: same document, ignored")
    return row["id"] if row else None


def process(c, docs: list[Incoming], who: str) -> None:
    fresh = [(i, d) for d in docs if (i := take(c, d))]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda x: reader.read(x[1].kind, x[1].body, who), fresh))
    for (doc_id, _), (fields, read_by, proposed) in zip(fresh, results, strict=True):
        c.execute("UPDATE documents SET fields = %s, read_by = %s, proposed = %s WHERE id = %s",
                  (Json(fields), read_by, proposed, doc_id))
    by_id = {f["id"]: f for f in docket(c, current_rules(c))}
    for _, doc in fresh:
        item = next(x for x in by_id[doc.file_id]["conditions"] if x["kind"] == doc.kind)
        failed = "; ".join(x["problem"] for x in item["checks"] if not x["ok"])
        log(c, doc.file_id, f"{item['label']}: " + (f"sent to review ({failed})" if failed else "cleared"))


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM files LIMIT 1")
    return {"status": "ok", "database": "postgresql"}


@app.get("/api/docket")
def get_docket() -> dict:
    with db.connect() as c:
        return view(c)


@app.post("/api/inbox/read")
def read_inbox(request: Request) -> dict:
    with db.connect() as c:
        rows = c.execute("UPDATE inbox SET handled = true WHERE NOT handled RETURNING id, file_id, kind, body").fetchall()
        rows.sort(key=lambda r: r["id"])
        process(c, [Incoming(**{k: r[k] for k in ("file_id", "kind", "body")}) for r in rows], visitor(request))
        return view(c)


@app.post("/api/documents", status_code=201)
def add_document(doc: Incoming, request: Request) -> dict:
    with db.connect() as c:
        process(c, [doc], visitor(request))
        return view(c)


def document(c, document_id: int) -> dict:
    row = c.execute("SELECT id, file_id, kind FROM documents WHERE id = %s AND NOT withdrawn FOR UPDATE",
                    (document_id,)).fetchone()
    if not row:
        raise HTTPException(404, "No such document")
    return row


@app.post("/api/documents/{document_id}/accept")
def accept(document_id: int, body: Note) -> dict:
    with db.connect() as c:
        d = document(c, document_id)
        c.execute("UPDATE documents SET accepted_note = %s WHERE id = %s", (body.note, document_id))
        log(c, d["file_id"], f"{rules.KINDS[d['kind']]}: accepted by a reviewer ({body.note})")
        return view(c)


@app.post("/api/documents/{document_id}/reject")
def reject(document_id: int) -> dict:
    with db.connect() as c:
        d = document(c, document_id)
        c.execute("UPDATE documents SET withdrawn = true WHERE file_id = %s AND kind = %s", (d["file_id"], d["kind"]))
        log(c, d["file_id"], f"{rules.KINDS[d['kind']]}: rejected, new copy needed")
        return view(c)


@app.post("/api/rules/preview")
def preview(proposed: Rules) -> dict:
    with db.connect() as c:
        before = docket(c, current_rules(c))
        after = {f["id"]: f for f in docket(c, proposed.model_dump())}
    changes = []
    for f in before:
        new = after[f["id"]]
        failed = [f"{y['problem']}: {y['detail']}"
                  for x, n in zip(f["conditions"], new["conditions"], strict=True) if x["status"] != n["status"]
                  for y in n["checks"] if not y["ok"]]
        if new["stage"] != f["stage"]:
            changes.append({"file_id": f["id"], "homeowner": f["homeowner"], "before": f["stage"],
                            "after": new["stage"], "why": failed})
    return {"changes": changes, "files_checked": len(before)}


@app.post("/api/rules")
def apply_rules(new: Rules) -> dict:
    with db.connect() as c:
        c.execute("UPDATE rules SET payoff_buffer_days = %(payoff_buffer_days)s, "
                  "insurance_days = %(insurance_days)s, max_cltv = %(max_cltv)s", new.model_dump())
        message = (f"Rules changed: payoff buffer {new.payoff_buffer_days} days, insurance {new.insurance_days} days, "
                   f"loan-to-value limit {new.max_cltv}%")
        c.execute("INSERT INTO events (message) VALUES (%s)", (message,))
        return view(c)


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    with db.connect() as c:
        return view(c)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
