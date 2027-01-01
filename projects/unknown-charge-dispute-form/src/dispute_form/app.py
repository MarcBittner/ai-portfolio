"""One page, one button. Standard library only."""
import html
import http.client
import json
import os
import pathlib
import re
import secrets
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import batch, claims, pipeline, robot

PAGE = pathlib.Path(__file__).with_name("page.html")
MAX_BODY = 2000


class Handler(BaseHTTPRequestHandler):
    timeout = 20
    server_version = "dispute-form"
    sys_version = ""

    def log_message(self, *args):
        pass

    def _send(self, status, body, kind="text/html; charset=utf-8", cookie=None):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", f"v={cookie}; Path=/; HttpOnly; SameSite=Lax")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, value):
        self._send(status, json.dumps(value), "application/json")

    def _visitor(self):
        jar = SimpleCookie(self.headers.get("Cookie", ""))
        value = jar["v"].value if "v" in jar else ""
        return value if re.fullmatch(r"[0-9a-f]{32}", value) else ""

    def _claims(self, body):
        """The old claims screen. Writes need the robot's token; a saved case is shown to its visitor only."""
        token = self.headers.get("X-Robot-Token", "")
        mine = self._visitor()
        own = mine and re.search(rf"[?&]key={mine}\.", self.path)
        robot_call = secrets.compare_digest(token, self.server.screen.token)
        if self.command == "GET" and self.path.startswith("/claims/case") and not (own or robot_call):
            return self._send(404, "No such claim")
        return self._send(*self.server.screen.handle(self.command, self.path, body, token))

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            return self._json(200, {"ok": True})
        if path == "/":
            return self._send(200, PAGE.read_text(), cookie=None if self._visitor() else secrets.token_hex(16))
        if path == "/api/start":
            return self._json(200, start())
        if path == "/api/count":
            return self._json(200, batch.results())
        if path.startswith("/claims/"):
            return self._claims("")
        if path.startswith("/case/"):
            page = case_page(path[len("/case/"):])
            return self._send(200 if page else 404, page or "No such message")
        return self._send(404, "Not found")

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self.close_connection = True
            return self._json(413, {"error": "That is longer than this page accepts."})
        body = self.rfile.read(length).decode("utf-8", "replace")
        path = self.path.split("?")[0]
        if path.startswith("/claims/"):
            return self._claims(body)
        visitor = self._visitor()
        if path in ("/api/run", "/api/reset") and not visitor:
            return self._json(409, {"error": "Reload the page first; it sets the cookie that keeps your cases apart."})
        if path == "/api/reset":
            self.server.screen.delete_visitor(visitor)
            return self._json(200, {"ok": True})
        if path == "/api/run":
            try:
                wording = json.loads(body)["wording"]
                case = {c["id"]: c for c in batch.load("demo.json")}[wording]
            except (ValueError, KeyError, TypeError):
                return self._json(422, {"error": "Choose one of the three wordings in the menu."})
            return self._run(visitor, case)
        return self._json(404, {"error": "Not found"})

    def _run(self, visitor, case):
        result = pipeline.run(case)
        key = f"{visitor}.{case['id']}"
        bot = robot.Robot(self.server.transport, self.server.screen.token)
        try:
            filing = bot.file(key, claims.form_values(result))
        except robot.TechnicalError:
            return self._json(424, {"error": "The claims screen did not answer after three tries. Press again."})
        except robot.BusinessError as error:
            return self._json(409, {"error": f"Not filed: {error}. A person has to look."})
        filing["link"] = f"/claims/case?key={key}"
        result["filing"] = filing
        del result["id"], result["charge"]
        return self._json(200, result)


def start():
    return {"wordings": [{"id": c["id"], "label": c["label"], "message": c["text"], "added": c["added"]}
                         for c in batch.load("demo.json")],
            "answers": {k: pipeline.recorded()[k] for k in ("model", "recorded")}}


def case_page(case_id):
    """One of the 120 messages that came out wrong, with what would catch it."""
    wrong = {w["id"]: w for g in batch.results()["groups"] for w in g["wrong"]}
    if case_id not in wrong:
        return None
    name = "dev.json" if case_id.startswith("d") else "held_out.json"
    case = next(c for c in batch.load(name) if c["id"] == case_id)
    r = pipeline.run(case)
    note = json.loads((pipeline.DATA / "misses.json").read_text()).get(case_id, "No note yet.")
    e = html.escape
    rows = "".join(f"<tr><th>{e(f['label'])}</th><td>{e(f['value'])}<br><small>{e(f['rests_on'])}</small></td></tr>"
                   for f in r["fields"]) or "<tr><td>No form was made.</td></tr>"
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,"
            f"initial-scale=1'><title>{e(wrong[case_id]['label'])}</title><style>body{{font:16px/1.5 system-ui;"
            "max-width:720px;margin:auto;padding:16px;color:#14202b}pre{white-space:pre-wrap;overflow-wrap:anywhere;"
            "background:#eef2f5;padding:12px;border-radius:8px;font:inherit}.box{overflow-x:auto}th,td{text-align:"
            "left;vertical-align:top;padding:6px 10px 6px 0;border-bottom:1px solid #d5dde4}</style>"
            f"<p><a href='/'>Back to the page</a></p><h1>{e(wrong[case_id]['label'])}: {e(wrong[case_id]['kind'])}</h1>"
            f"<h2>What came out wrong</h2><ul>{''.join(f'<li>{e(x)}</li>' for x in wrong[case_id]['errors'])}</ul>"
            f"<h2>What would catch it</h2><p>{e(note)}</p><h2>The message, as the AI saw it</h2>"
            f"<pre>{e(r['seen_by_ai'])}</pre><h2>What the program made</h2><p>{e(r['sentence'])}</p>"
            f"<div class=box><table>{rows}</table></div></html>")


def make_server(port, host="0.0.0.0"):
    batch.results()  # counted once, before the first visitor
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    httpd.screen = claims.Screen()

    def transport(method, path, body, token):
        conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=5)
        try:
            conn.request(method, path, body, {"X-Robot-Token": token,
                                              "Content-Type": "application/x-www-form-urlencoded"})
            res = conn.getresponse()
            return res.status, res.read().decode()
        finally:
            conn.close()

    httpd.transport = transport
    return httpd


def main():
    make_server(int(os.environ.get("PORT", "8080"))).serve_forever()


if __name__ == "__main__":
    main()
