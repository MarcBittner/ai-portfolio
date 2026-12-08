import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest


class _Gateway(BaseHTTPRequestHandler):
    """Chat-only gateway like the real one: no id/usage, ignores stream and tools."""
    reply = "Routers fall back when the first provider errors."

    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("content-length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        if not body.get("messages"):
            self._send(422, {"detail": [{"msg": "field required"}]})
            return
        self._send(200, {"object": "chat.completion", "model": "qwen-test",
                         "choices": [{"index": 0, "finish_reason": "stop",
                                      "message": {"role": "assistant", "content": type(self).reply}}],
                         "x_tier": "fallback", "x_label": "small CPU model"})

    def _send(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture()
def gateway():
    srv = HTTPServer(("127.0.0.1", 0), _Gateway)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}", _Gateway
    srv.shutdown()
