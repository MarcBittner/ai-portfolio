"""The page and its four routes, on the standard library. Nothing a visitor sends is stored or run."""
import json
import os
import re
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import company, run, tickets, view

WEB = Path(__file__).parent / "web"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
MOST_BYTES = 2000


def make(port: int) -> ThreadingHTTPServer:
    data = company.load()
    desk = tickets.Desk()
    shown = [i for i in data.instructions["new"] if i.get("on_page", True)]

    class Handler(BaseHTTPRequestHandler):
        timeout = 20
        server_version = "helpercheck"
        sys_version = ""

        def reply(self, status, body, kind="application/json", cookie=None):
            raw = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("content-type", f"{kind}; charset=utf-8")
            self.send_header("content-length", str(len(raw)))
            self.send_header("cache-control", "no-store")
            self.send_header("x-content-type-options", "nosniff")
            self.send_header("content-security-policy", "default-src 'self'")
            if cookie:
                self.send_header("set-cookie", f"v={cookie}; Path=/; HttpOnly; SameSite=Lax")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(raw)

        def visitor(self):
            found = re.search(r"(?:^|;\s*)v=([0-9a-f]{32})(?:;|$)", self.headers.get("cookie", ""))
            return (found[1], None) if found else (new := secrets.token_hex(16), new)

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path == "/health":
                return self.reply(200, {"status": "ok"})
            if url.path in FILES:
                name, kind = FILES[url.path]
                return self.reply(200, (WEB / name).read_bytes(), kind)
            if url.path == "/api/start":
                return self.reply(200, {"in_use": data.instructions["in_use"]["text"], "choices": shown,
                                        "recorded": run.recording().get("date", "")})
            if url.path == "/api/check":
                version = parse_qs(url.query).get("version", [""])[0]
                if version not in {i["id"] for i in shown}:
                    return self.reply(422, {"message": "Choose one of the sentences on the page."})
                visitor, cookie = self.visitor()
                result = run.check(data, data.sentence(version))
                if result["status"] != "not_tested":
                    result["cases"] = view.cases(data, result, desk, visitor)
                    del result["judged"]
                return self.reply(200, result, cookie=cookie)
            return self.reply(404, {"message": "No such page."})

        do_HEAD = do_GET

        def do_POST(self):
            path = urlsplit(self.path).path
            try:
                length = int(self.headers.get("content-length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MOST_BYTES:
                self.close_connection = True
                return self.reply(413, {"message": "Too much was sent."})
            raw = self.rfile.read(length)
            visitor, cookie = self.visitor()
            if path == "/api/reset":
                desk.reset(visitor)
                return self.reply(200, {"tickets": 0}, cookie=cookie)
            if path != "/api/tickets":
                return self.reply(404, {"message": "No such page."})
            try:
                sent = json.loads(raw)
                key, fields = sent["key"], sent["fields"]
                if not isinstance(key, str) or not isinstance(fields, dict) \
                        or not all(isinstance(v, str) for v in fields.values()):
                    raise ValueError
            except (ValueError, KeyError, TypeError, RecursionError):
                return self.reply(422, {"message": "That is not a proposal."})
            try:
                opened = desk.open(visitor, key, fields)
            except tickets.Refused as refused:
                return self.reply(409, {"message": str(refused)})
            return self.reply(200, {**opened, "open_tickets": desk.count(visitor)})

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("0.0.0.0", port), Handler)


if __name__ == "__main__":
    make(int(os.environ.get("PORT", "8080"))).serve_forever()
