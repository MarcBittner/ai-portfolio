import json
import os
import secrets
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from .bench import correct
from .corpus import make_document
from .engine import PIPELINES, ask, index, page_png
from .layout import TooLarge

MAX_BYTES = 2_000_000
MAX_UPLOADS = 5
SAMPLES = [("continued", 9100, False, "Sites table that runs on to page 2 with no repeated header"),
           ("restyled", 9106, True, "A style the model never trained on"),
           ("compact", 9101, False, "A second operating report")]
STATIC = Path(__file__).parent / "static"

lock = threading.Lock()
samples: dict[str, dict] = {}
uploads: OrderedDict[str, dict] = OrderedDict()
state: dict = {}


def load() -> None:
    folder = Path(os.environ.get("DOCQA_ARTIFACTS", "artifacts"))
    if not (folder / "roles.npz").exists():
        from .build import main

        main(str(folder))
    with np.load(folder / "roles.npz") as saved:
        net = {name: saved[name] for name in saved.files}
    state["bench"] = json.loads((folder / "bench.json").read_text())
    state["net"] = net
    for key, seed, unseen, label in SAMPLES:
        doc = make_document(seed, unseen)
        samples[key] = {"id": key, "title": doc.title, "label": label, "pdf": doc.pdf, "index": index(doc.pdf, net),
                        "questions": doc.questions}


@asynccontextmanager
async def lifespan(_: FastAPI):
    load()
    yield


app = FastAPI(title="Table-grounded document QA", lifespan=lifespan)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BYTES + 10_000):
        return JSONResponse({"detail": "The file is over 2 MB."}, status_code=413)
    return await call_next(request)


def find(doc_id: str) -> dict:
    doc = samples.get(doc_id) or uploads.get(doc_id)
    if doc is None:
        raise HTTPException(404, "That document is gone. Uploads are kept only for a short time.")
    return doc


def describe(doc: dict) -> dict:
    return {"id": doc["id"], "title": doc["title"], "label": doc["label"], "pages": len(doc["index"].text),
            "questions": [{"text": q.text, "kind": q.kind, "expected": q.answer} for q in doc["questions"]]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/documents")
def documents() -> list[dict]:
    return [describe(d) for d in samples.values()]


@app.post("/api/documents", status_code=201)
def upload(file: UploadFile) -> dict:
    pdf = file.file.read(MAX_BYTES + 1)
    if len(pdf) > MAX_BYTES:
        raise HTTPException(413, "The file is over 2 MB.")
    if not pdf.startswith(b"%PDF-"):
        raise HTTPException(422, "That is not a PDF.")
    try:
        with lock:
            idx = index(pdf, state["net"])
    except TooLarge as e:
        raise HTTPException(422, f"The document has {e}.") from e
    except Exception as e:
        raise HTTPException(422, "The PDF could not be read.") from e
    if not any(t.strip() for t in idx.text):
        raise HTTPException(422, "The PDF has no text layer. Scanned pages are not supported.")
    doc_id = secrets.token_urlsafe(12)
    doc = {"id": doc_id, "title": (file.filename or "upload.pdf")[:80], "label": "Your file", "pdf": pdf, "index": idx,
           "questions": []}
    with lock:
        uploads[doc_id] = doc
        while len(uploads) > MAX_UPLOADS:
            uploads.popitem(last=False)
    return describe(doc)


@app.get("/api/documents/{doc_id}/pages/{number}.png")
def page(doc_id: str, number: int) -> Response:
    doc = find(doc_id)
    if not 1 <= number <= len(doc["index"].text):
        raise HTTPException(404, "No such page.")
    try:
        with lock:
            png = page_png(doc["pdf"], number)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return Response(png, media_type="image/png")


@app.get("/api/documents/{doc_id}/file.pdf")
def file(doc_id: str) -> Response:
    return Response(find(doc_id)["pdf"], media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{doc_id}.pdf"'})


@app.get("/api/documents/{doc_id}/tables")
def tables(doc_id: str, pipeline: str = "model") -> list[dict]:
    parsed = find(doc_id)["index"].parsed
    if pipeline not in parsed:
        raise HTTPException(422, "pipeline is rules or model")
    return [{"title": t.title, "units": t.units, "columns": t.columns, "pages": t.pages,
             "rows": [{"label": r.label, "page": r.page, "total": r.total,
                       "values": [r.values[i].cell.text if i in r.values else "" for i in range(len(t.columns))]} for r in t.rows]}
            for t in parsed[pipeline].tables]


class Ask(BaseModel):
    document: str = Field(max_length=40)
    question: str = Field(min_length=3, max_length=300)


@app.post("/api/ask")
def ask_question(body: Ask) -> dict:
    doc = find(body.document)
    known = next((q for q in doc["questions"] if q.text == body.question), None)
    out = []
    for key, name in PIPELINES.items():
        a = ask(doc["index"], body.question, key)
        out.append({"pipeline": key, "name": name, "value": a.value, "display": a.display, "reason": a.reason, "steps": a.steps,
                    "citations": [{"page": c.page, "box": c.box, "text": c.text} for c in a.citations],
                    "correct": correct(known.answer, a.value) if known else None})
    return {"expected": known.answer if known else None, "checked": known is not None, "answers": out}


@app.get("/api/bench")
def bench() -> dict:
    return state["bench"]


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")
