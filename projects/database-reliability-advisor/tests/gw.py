import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer


def make_gateway(reply, tier="fallback"):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("content-length", 0)))
            body = json.dumps({"model": "qwen", "x_tier": tier, "x_label": "small CPU model",
                               "choices": [{"message": {"content": reply}}]}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv
