import os
from http.server import BaseHTTPRequestHandler, HTTPServer

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            body, ct = b"ok", "text/plain"
        else:
            body, ct = open("/app/index.html", "rb").read(), "text/html"
        self.send_response(200)
        self.send_header("Content-Type", ct)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass

HTTPServer(("0.0.0.0", int(os.environ["PORT"])), H).serve_forever()
