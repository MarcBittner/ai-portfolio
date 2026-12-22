"""HTTP layer only: read the request, call transform, return JSON."""

import io
import time

from flask import Flask, jsonify, render_template, request
from pypdf import PdfReader
from werkzeug.exceptions import HTTPException

from .samples import SAMPLES
from .transform import transform

MAX_BYTES = 2_000_000
MAX_CHARS = 20_000
MAX_BATCH = 500
MAX_PAGES = 5


class BadDocument(ValueError):
    pass


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES
    app.json.sort_keys = False

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.get("/api/v1/samples")
    def samples():
        return jsonify(SAMPLES)

    @app.post("/api/v1/documents")
    def one_document():
        upload = request.files.get("file")
        text = pdf_text(upload) if upload else json_body().get("text")
        return jsonify(transform(checked(text)))

    @app.post("/api/v1/documents/batch")
    def batch():
        documents = json_body().get("documents")
        if not isinstance(documents, list) or not 1 <= len(documents) <= MAX_BATCH:
            raise BadDocument(f"'documents' must be a list of 1 to {MAX_BATCH} strings")
        started = time.perf_counter()
        results = [transform_or_reject(text) for text in documents]
        counts = {status: 0 for status in ("ok", "needs_review", "rejected")}
        for result in results:
            counts[result["status"]] += 1
        milliseconds = round((time.perf_counter() - started) * 1000, 1)
        return jsonify(counts=counts, milliseconds=milliseconds, results=results)

    @app.errorhandler(BadDocument)
    def bad_document(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(HTTPException)
    def http_error(error):
        return jsonify(error=error.description), error.code

    return app


def json_body() -> dict:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise BadDocument("send a JSON object, or a PDF as the 'file' form field")
    return body


def checked(text) -> str:
    if not isinstance(text, str) or not text.strip():
        raise BadDocument("'text' must be a non-empty string")
    if len(text) > MAX_CHARS:
        raise BadDocument(f"a document is at most {MAX_CHARS} characters")
    return text


def transform_or_reject(text) -> dict:
    """One bad document is reported in place and never fails the batch."""
    try:
        return transform(checked(text))
    except BadDocument as error:
        return {"id": None, "type": None, "status": "rejected", "reasons": [str(error)]}


def pdf_text(upload) -> str:
    try:
        pages = PdfReader(io.BytesIO(upload.read())).pages
        if len(pages) > MAX_PAGES:
            raise BadDocument(f"a PDF is at most {MAX_PAGES} pages")
        text = "\n".join(page.extract_text() for page in pages)
    except BadDocument:
        raise
    except Exception as error:  # pypdf raises many unrelated types on a damaged file
        raise BadDocument("that file is not a readable PDF") from error
    if not text.strip():
        raise BadDocument("the PDF has no text layer; a scanned page needs OCR first")
    return text
