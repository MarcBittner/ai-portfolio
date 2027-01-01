"""Serves the page and the stored result. Standard library only: everything was calculated at build time."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent


def answer(result: dict, path: str) -> tuple[int, str, bytes]:
    url = urlsplit(path)
    if url.path == "/health":
        return 200, "application/json", b'{"ok":true}'
    if url.path == "/":
        return 200, "text/html; charset=utf-8", (HERE / "static" / "index.html").read_bytes()
    if url.path == "/api/report":
        wait = parse_qs(url.query).get("wait", ["3"])[0][:4]
        if wait not in result["waits"]:
            return 422, "application/json", b'{"error":"The waiting time is 0, 1, 2, 3 or 6 months."}'
        body = dict(wait=wait, report=result["waits"][wait], count=result["count"], moved=result["moved"],
                    needs_hospital=result["needs_hospital"])
        return 200, "application/json", json.dumps(body).encode()
    return 404, "application/json", b'{"error":"Nothing here."}'


def make_server(result: dict, port: int) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        timeout = 20

        def do_GET(self):
            self.reply(*answer(result, self.path))

        do_HEAD = do_GET

        def log_message(self, *args):
            pass  # no visitor addresses are kept

        def reply(self, status: int, kind: str, body: bytes):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

    return ThreadingHTTPServer(("0.0.0.0", port), Handler)


def main() -> None:
    path = Path(os.environ.get("RESULT_PATH", HERE / "data" / "result.json"))
    make_server(json.loads(path.read_text()), int(os.environ.get("PORT", "8080"))).serve_forever()


if __name__ == "__main__":
    main()
