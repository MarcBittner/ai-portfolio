"""Serves the built page and asks the model gateway for one report about one listed endpoint."""

import json
import os
import time
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB = Path(__file__).resolve().parent / "dist"
PER_MINUTE = 20
calls: list[float] = []


def ask_model(endpoint: str) -> tuple[int, dict]:
    ask = json.loads((WEB / "prompts.json").read_text()).get(endpoint)
    if ask is None:
        return 400, {"error": 'field "endpoint" is not a listed endpoint'}
    gateway = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not gateway:
        return 503, {"error": "no live model is connected here"}
    now = time.monotonic()
    calls[:] = [t for t in calls if now - t < 60]
    if len(calls) >= PER_MINUTE:
        return 429, {"error": "the live model is at its limit for this minute"}
    calls.append(now)
    body = {"messages": [{"role": "system", "content": ask["system"]}, {"role": "user", "content": ask["user"]}], "max_tokens": 220}
    req = urllib.request.Request(gateway + "/v1/chat/completions", data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            reply = json.loads(res.read())
        text = str(reply["choices"][0]["message"]["content"])[:2000]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return 502, {"error": "the model service did not answer"}
    return 200, {"text": text, "model": str(reply.get("x_label") or "a live model")}


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def reply(self, status: int, data: dict) -> None:
        raw = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def end_headers(self) -> None:
        self.send_header("cache-control", "private, no-store")
        self.send_header("x-content-type-options", "nosniff")
        super().end_headers()

    def list_directory(self, path):  # noqa: ARG002
        self.send_error(404)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.reply(200, {"ok": True})
        else:
            super().do_GET()

    def do_POST(self) -> None:
        if self.path != "/api/propose":
            self.reply(404, {"error": "not found"})
            return
        try:
            size = int(self.headers.get("content-length") or 0)
            if not 0 < size <= 200:
                raise ValueError
            endpoint = json.loads(self.rfile.read(size))["endpoint"]
            if not isinstance(endpoint, str):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            self.reply(400, {"error": 'field "endpoint" is required'})
            return
        self.reply(*ask_model(endpoint))


def serve(port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("0.0.0.0", port), lambda *a: Handler(*a, directory=str(WEB)))


if __name__ == "__main__":
    serve(int(os.environ.get("PORT", "8080"))).serve_forever()
