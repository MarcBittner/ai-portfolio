"""HTTP: the page, the JSON routes and a small MCP endpoint. Nothing a visitor sends is stored."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import check, data, figures

PAGE = Path(__file__).with_name("index.html")
MAX_BODY = 400_000
SAMPLE = data.sample_csv()


def _text(body: dict, key: str, default: str = "") -> str:
    value = body.get(key, default)
    if not isinstance(value, str):
        raise ValueError(f"{key}: must be text")  # noqa: TRY004
    return value


def _figures(body: dict) -> list[dict]:
    window = body.get("window", 90)
    if type(window) is not int:
        raise ValueError("window: must be a whole number")
    return figures.compute(figures.parse(_text(body, "csv") or SAMPLE), window)


def figures_route(body: dict) -> dict:
    found = _figures(body)
    return {
        "figures": found,
        "flawed": check.sample_draft(found, True),
        "corrected": check.sample_draft(found, False),
        "sample": not _text(body, "csv"),
    }


ROUTES = {
    "/api/figures": figures_route,
    "/api/check": lambda b: check.check_draft(_text(b, "draft"), _figures(b)),
    "/api/approve": lambda b: check.approve(_text(b, "draft"), _figures(b), _text(b, "reviewer")),
}

_WINDOW = {"type": "integer", "enum": list(figures.WINDOWS)}
_CSV = {"type": "string", "description": "customer,date,amount,channel; empty uses the made-up sample"}
TOOLS = {
    "get_figures": ("/api/figures", "Compute the second-order figures from order rows.", {"csv": _CSV, "window": _WINDOW}),
    "check_draft": ("/api/check", "Check each drafted line against the figures. A person approves; no tool can.",
                    {"draft": {"type": "string"}, "csv": _CSV, "window": _WINDOW}),
}


def mcp(message: dict) -> dict | None:
    if "id" not in message:
        return None
    reply = {"jsonrpc": "2.0", "id": message["id"]}
    method, params = message.get("method"), message.get("params")
    params = params if isinstance(params, dict) else {}
    if method == "initialize":
        reply["result"] = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                           "serverInfo": {"name": "client-report-figure-check", "version": "0.1.0"}}
    elif method == "ping":
        reply["result"] = {}
    elif method == "tools/list":
        reply["result"] = {"tools": [
            {"name": n, "description": d, "inputSchema": {"type": "object", "properties": p}}
            for n, (_, d, p) in TOOLS.items()]}
    elif method == "tools/call" and params.get("name") in TOOLS:
        args = params.get("arguments")
        try:
            out, error = ROUTES[TOOLS[params["name"]][0]](args if isinstance(args, dict) else {}), False
        except ValueError as exc:
            out, error = {"error": str(exc)}, True
        reply["result"] = {"content": [{"type": "text", "text": json.dumps(out)}], "isError": error}
    else:
        reply["error"] = {"code": -32601, "message": "unknown method or tool"}
    return reply


def handle(path: str, raw: bytes) -> tuple[int, dict | None]:
    try:
        body = json.loads(raw or b"{}")
    except (ValueError, RecursionError):
        return 400, {"error": "body: not JSON"}
    if not isinstance(body, dict):
        return 400, {"error": "body: must be a JSON object"}
    if path == "/mcp":
        reply = mcp(body)
        return (202, None) if reply is None else (200, reply)
    if path not in ROUTES:
        return 404, {"error": "no such address"}
    try:
        return 200, ROUTES[path](body)
    except ValueError as exc:
        return 422, {"error": str(exc)}


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def _send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif path == "/health":
            self._send(200, b'{"ok":true}', "application/json")
        else:
            self._send(404, b'{"error":"no such address"}', "application/json")

    do_HEAD = do_GET

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self._send(413, b'{"error":"body: too large"}', "application/json")
            return
        status, out = handle(self.path.split("?")[0], self.rfile.read(length))
        self._send(status, b"" if out is None else json.dumps(out).encode(), "application/json")


def serve() -> None:
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
