import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from gpudesk import core

PAGE = (Path(__file__).parent / "static" / "index.html").read_bytes()


class Handler(BaseHTTPRequestHandler):
    server_version = "desk"
    sys_version = ""
    timeout = 15

    def log_message(self, *args):
        pass

    def _send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif path == "/health":
            self._send(200, {"ok": True})
        elif path == "/api/scenarios":
            self._send(200, core.SCENARIOS)
        else:
            self._send(404, {"error": "Not found."})

    do_HEAD = do_GET

    def do_POST(self):
        if self.path != "/api/analyze":
            return self._send(404, {"error": "Not found."})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 < length <= 50000:
                raise core.BadInput("The request is empty or too large.")
            ask = json.loads(self.rfile.read(length))
            if not isinstance(ask, dict):
                raise core.BadInput("Send a JSON object.")
            result = core.analyze(ask.get("log"), ask)
            tried = core.try_action(result, ask["action"]) if isinstance(ask.get("action"), str) else None
        except core.BadInput as error:
            return self._send(400, {"error": str(error)})
        except (ValueError, RecursionError, OverflowError):
            return self._send(400, {"error": "That is not valid JSON."})
        self._send(200, {**result, "tried": tried, "postmortem": core.postmortem(result, tried),
                         "actions": core.ACTIONS})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
