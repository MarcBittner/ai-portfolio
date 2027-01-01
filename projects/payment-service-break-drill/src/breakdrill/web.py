"""The page and its three calls. No sign-in: a visitor can pick from the listed choices and nothing else."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

STATIC = Path(__file__).parent / "static"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}


def state_for(service, run_id):
    run = service.run_data
    busy = service.lock.locked()
    mine = bool(run) and run["id"] == run_id
    other = busy and not mine and bool(run) and not run["done"]
    return {
        "ready": service.ready,
        "busy_other": other,
        # While another visitor's drill runs, its parts and counter are theirs.
        "parts": None if other else service.parts(),
        "accepted": None if other else len(service.accepted),
        "run": run if mine else None,
    }


class Handler(BaseHTTPRequestHandler):
    service = None
    protocol_version = "HTTP/1.1"
    timeout = 20

    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/health":
            return self.send(200, {"status": "ok", "service_ready": self.service.ready})
        if url.path == "/api/state":
            self.service.watch()
            return self.send(200, state_for(self.service, parse_qs(url.query).get("run", [""])[0]))
        if url.path in FILES:
            name, kind = FILES[url.path]
            return self.send(200, (STATIC / name).read_bytes(), kind)
        self.send(404, {"error": "no such page"})

    do_HEAD = do_GET

    def body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= 500:
            self.close_connection = True
            raise ValueError("bad length")
        data = json.loads(self.rfile.read(length))
        if not isinstance(data, dict):
            raise TypeError("not an object")
        return data

    def do_POST(self):
        try:
            data = self.body()
            if self.path == "/api/run":
                return self.start_run(data)
            if self.path == "/api/reset":
                return self.reset()
        except (ValueError, TypeError):
            return self.send(422, {"error": "That is not one of the choices."})
        self.close_connection = True
        self.send(404, {"error": "no such call"})

    def start_run(self, data):
        if not self.service.ready and not self.service.lock.locked():
            return self.send(409, {"error": "The service is still starting. Try again in a few seconds."})
        run = self.service.claim(data.get("kind"), data.get("weakness") or False, data.get("when", 3))
        if run is None:
            last = self.service.run_data
            if last is None or last["done"]:  # nobody's drill: the service is being put back as new
                return self.send(409, {"error": "The service is being reset. Try again in a few seconds."})
            return self.send(409, {"error": "Another drill is running. Yours can start when it ends."})
        threading.Thread(target=self.service.execute, args=(run,), daemon=True).start()
        self.send(202, {"run": run["id"]})

    def reset(self):
        if not self.service.lock.acquire(blocking=False):
            return self.send(409, {"error": "A drill is running. The sample data is put back when it ends."})
        try:
            self.service.run_data = None
            self.service.rebuild()
        finally:
            self.service.lock.release()
        self.send(200, {"reset": True})

    def log_message(self, *args):
        pass


def make_server(service, port):
    handler = type("BoundHandler", (Handler,), {"service": service})
    return ThreadingHTTPServer(("0.0.0.0", port), handler)
