"""Three read-only addresses. The visitor's choice lives in the address, so visitors never share state."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from buyercash import engine, export, page

DATA = engine.load()


def _number(query: dict, name: str, allowed) -> int | None:
    text = query.get(name, [""])[0]
    return int(text) if text in {str(a) for a in allowed} else None


def respond(target: str) -> tuple[int, str, str, dict]:
    """Status, content type, body and extra headers for one request target."""
    url = urlsplit(target)
    query = parse_qs(url.query)
    prices = DATA.assumptions["prices"]
    price = _number(query, "price", prices)
    if url.path == "/health":
        return 200, "text/plain; charset=utf-8", "ok", {}
    if url.path not in ("/", "/plan.csv"):
        return 404, "text/plain; charset=utf-8", "Not found", {}
    if "price" in query and price is None:
        offered = ", ".join(f"${p:,}" for p in prices)
        return 422, "text/plain; charset=utf-8", f"The price has to be one of {offered}.", {}
    if url.path == "/plan.csv":
        headers = {"Content-Disposition": 'attachment; filename="plan.csv"'}
        text = export.plan_csv(DATA, price or DATA.assumptions["default_price"])
        return 200, "text/csv; charset=utf-8", text, headers
    tour = _number(query, "tour", range(1, 5)) or 0
    if tour and not price:
        tour = 0
    body = page.render(DATA, price, _number(query, "before", prices), tour)
    return 200, "text/html; charset=utf-8", body, {}


class Handler(BaseHTTPRequestHandler):
    timeout = 10
    server_version = "plan"
    sys_version = ""

    def do_GET(self):
        self._answer(send_body=True)

    def do_HEAD(self):
        self._answer(send_body=False)

    def _answer(self, send_body: bool):
        status, content_type, text, headers = respond(self.path)
        body = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'",
        )
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        if send_body:
            self.wfile.write(body)


def make_server(port: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)
