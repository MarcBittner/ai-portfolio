"""A small read-only web server. It keeps nothing about a visitor."""

import io
import json
import os
import subprocess
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from freeorpaid import features, runner
from freeorpaid.paths import DIST, TOOL

WEB = Path(__file__).resolve().parent / "web"
PAGES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
WHEEL = "lastgood-1.0.0-py3-none-any.whl"
SOURCE = "lastgood-1.0.0-source.zip"
# Each run starts a few short Python processes, so only a few go at once.
SLOTS = threading.BoundedSemaphore(2)


def source_zip():
    out = io.BytesIO()
    skip = {"__pycache__", "build", ".pytest_cache", ".ruff_cache"}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(TOOL.rglob("*")):
            parts = path.relative_to(TOOL).parts
            if path.is_file() and not skip & set(parts) and not any(p.endswith(".egg-info") for p in parts):
                z.write(path, "/".join(("lastgood-1.0.0", *parts)))
    return out.getvalue()


def start_info():
    measured = Path(__file__).resolve().parent / "measured.json"
    return {
        "features": [{"id": f.id, "title": f.title} for f in features.FEATURES],
        "first": "doubles",
        "wheel": WHEEL if (DIST / WHEEL).is_file() else None,
        "source": SOURCE,
        "measured": json.loads(measured.read_text()) if measured.is_file() else None,
        "article": features.ARTICLE,
        "handbook": features.HANDBOOK,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "freeorpaid"
    sys_version = ""
    timeout = 30

    def log_message(self, format, *args):
        # The usual log line starts with the caller's address. The demo has no use for it.
        print(format % args, file=sys.stderr)

    def send(self, status, body, kind="application/json", headers=()):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        self.send_header("Cache-Control", "no-store")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/health":
            return self.send(200, {"ok": True})
        if url.path in PAGES:
            name, kind = PAGES[url.path]
            return self.send(200, (WEB / name).read_bytes(), kind)
        if url.path == "/api/start":
            return self.send(200, start_info())
        if url.path in ("/api/ask", "/api/move"):
            feature = parse_qs(url.query).get("feature", [""])[0]
            if feature not in features.BY_ID:
                return self.send(422, {"error": "Pick one of the ten features in the list."})
            if url.path == "/api/ask":
                return self.send(200, features.answer(feature))
            return self.move(feature)
        if url.path == f"/download/{SOURCE}":
            return self.download(SOURCE, source_zip())
        if url.path == f"/download/{WHEEL}" and (DIST / WHEEL).is_file():
            return self.download(WHEEL, (DIST / WHEEL).read_bytes())
        return self.send(404, {"error": "There is nothing at this address."})

    do_HEAD = do_GET

    def download(self, name, body):
        headers = [("Content-Disposition", f'attachment; filename="{name}"')]
        return self.send(200, body, "application/octet-stream", headers)

    def move(self, feature):
        if not SLOTS.acquire(timeout=30):
            return self.send(409, {"error": "The demo is busy. Press the button again in a moment."})
        try:
            run = runner.move(feature)
        except (OSError, subprocess.SubprocessError, IndexError):
            self.log_error("run failed for %s", feature)
            return self.send(409, {"error": "The run did not finish. Press the button again."})
        finally:
            SLOTS.release()
        now = features.other(features.BY_ID[feature].side)
        return self.send(200, {
            "id": feature, "side": now, "users": features.users_after(feature),
            "still_paid": features.still_paid(feature), **run,
        })

    def refuse(self):
        self.send(405, {"error": "This page only reads."}, headers=[("Allow", "GET, HEAD")])

    do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = refuse


def make_server(host, port):
    return ThreadingHTTPServer((host, port), Handler)


def main():
    make_server("0.0.0.0", int(os.environ.get("PORT", "8080"))).serve_forever()
