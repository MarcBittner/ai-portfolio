import gzip
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "dist"
TEXT = {".html", ".css", ".js", ".txt", ".svg"}
for suffix, kind in {".js": "text/javascript", ".woff2": "font/woff2", ".webp": "image/webp"}.items():
    mimetypes.add_type(kind, suffix)


def load():
    # Everything served is read once: a request can only name a key of this table.
    files = {}
    for path in ROOT.rglob("*"):
        if path.is_file():
            name = "/" + path.relative_to(ROOT).as_posix()
            data = path.read_bytes()
            kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
            if path.suffix in TEXT:
                kind += "; charset=utf-8"
            packed = gzip.compress(data, 9) if path.suffix in TEXT else None
            files[name] = (kind, data, packed)
            if name.endswith("/index.html"):
                files[name.removesuffix("index.html")] = files[name]
    return files


FILES = load()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 20

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            return self.send(200, "text/plain", b"ok", "no-store")
        if path == "/de":
            path = "/de/"
        found = FILES.get(path)
        if not found:
            return self.send(404, "text/plain", b"not found", "no-store")
        kind, data, packed = found
        cache = "public, max-age=31536000, immutable" if path.startswith("/assets/") else "no-cache"
        if packed and "gzip" in self.headers.get("Accept-Encoding", ""):
            return self.send(200, kind, packed, cache, "gzip")
        self.send(200, kind, data, cache)

    do_HEAD = do_GET

    def send(self, status, kind, data, cache, encoding=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if encoding:
            self.send_header("Content-Encoding", encoding)
            self.send_header("Vary", "Accept-Encoding")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        # A visitor who closes the tab mid-download is not worth a traceback.
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


if __name__ == "__main__":
    Server(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
