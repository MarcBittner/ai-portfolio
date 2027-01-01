"""One small web server: the page and four read-only or stateless routes. Each visitor's choice stays in the browser."""
import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import note
from .count import count
from .load import InputFault, load_brand
from .report import GOOD_AT, headline
from .sort import AGES, CHOICES, database, normal, post_ads, rate, sort_week

HERE = Path(__file__).parent
DATA = HERE.parents[1] / "data" / "oat"
ANSWERS = HERE.parents[1] / "cases" / "older_cases.csv"
BODY_LIMIT = 2000


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _choice(value):
    if value not in CHOICES:
        raise Refused(422, "There is no such choice.")
    return value


def _sorted(folder, choice):
    brand = load_brand(folder)  # read on every request, so a corrected file is seen at once
    db = database(brand)
    return brand, db, sort_week(brand, choice, db)


def sort_result(folder, choice):
    brand, db, posts = _sorted(folder, _choice(choice))
    tally = count(brand, choice, ANSWERS, db)
    tally.pop("verdicts")
    sentences = note.build(posts, choice)
    for s in sentences:
        del s["fix_template"]
    return {"brand": brand["meta"]["brand"], "week_start": brand["meta"]["week_start"],
            "week_end": brand["meta"]["week_end"], "choice": choice,
            "choices": [{"id": k, "label": v, "good_at": GOOD_AT[k]} for k, v in CHOICES.items()],
            "headline": headline(posts, choice), "posts": posts, "count": tally, "note": sentences,
            "note_source": note.SOURCE}


def post_evidence(folder, choice, post_id):
    brand, db, posts = _sorted(folder, _choice(choice))
    found = next((p for p in posts if p["id"] == post_id), None)
    if found is None:
        raise Refused(404, "There is no such post last week.")
    post = brand["posts"][post_id]
    metric = {"total": "shown", "earned": "earned", "shares": "rate"}[choice]
    series = []
    for age in AGES:
        if age not in post.readings:
            continue
        r = post.readings[age]
        if choice == "total":
            mine = r.shown
        elif choice == "earned":
            ran = any((a.start - post.created) / 3600 < age for a in post_ads(post))
            mine = r.organic if r.organic is not None else (None if ran else r.shown)
        else:
            mine = rate(post.network, r)
        series.append({"age_h": age, "value": mine, "shown": r.shown, "organic": r.organic,
                       "normal": normal(db, post, age, metric)})
    fields = json.loads((HERE / "fields.json").read_text())
    return {**found, "choice": choice, "series": series, "fields_definition": fields["definition"],
            "fields_near": fields["near"], "fields_checked": fields["checked"],
            "fields": [f for f in fields["fields"] if f["network"] == post.network]}


def release(folder, body):
    try:
        asked = json.loads(body)
        choice, name, accepted = asked["choice"], asked["name"], asked["accepted"]
        if not isinstance(name, str) or not isinstance(accepted, list) or not isinstance(choice, str):
            raise TypeError
    except (ValueError, KeyError, TypeError):
        raise Refused(422, "The request needs a choice, a name and the accepted corrections.") from None
    _, _, posts = _sorted(folder, _choice(choice))
    try:
        return {"note": note.release(note.build(posts, choice), name, accepted)}
    except note.Closed as e:
        raise Refused(409, str(e)) from None


class Handler(BaseHTTPRequestHandler):
    timeout = 20
    folder = DATA

    def log_request(self, code="-", size="-"):
        pass  # visitors' addresses are not written down

    def send(self, status, body, kind="application/json"):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def answer(self, work):
        try:
            self.send(200, json.dumps(work()))
        except Refused as e:
            self.send(e.status, json.dumps({"error": str(e)}))
        except InputFault as e:
            self.send(422, json.dumps({"error": f"A file could not be read. {e}"}))
        except Exception:  # noqa: BLE001 - the visitor gets a plain sentence, never a traceback
            self.log_error("request failed")
            self.send(HTTPStatus.INTERNAL_SERVER_ERROR, json.dumps({"error": "Something went wrong here."}))

    def do_GET(self):
        url = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/health":
            self.send(200, '{"ok": true}')
        elif url.path == "/":
            self.send(200, (HERE / "index.html").read_text(), "text/html")
        elif url.path == "/api/sort":
            self.answer(lambda: sort_result(self.folder, query.get("choice", "earned")))
        elif url.path == "/api/post":
            self.answer(lambda: post_evidence(self.folder, query.get("choice", "earned"), query.get("id")))
        else:
            self.send(404, '{"error": "There is nothing here."}')

    do_HEAD = do_GET

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if urlsplit(self.path).path != "/api/release":
            self.send(404, '{"error": "There is nothing here."}')
        elif not 0 < length <= BODY_LIMIT:
            self.close_connection = True
            self.send(422, '{"error": "That request is too long or empty."}')
        else:
            body = self.rfile.read(length)
            self.answer(lambda: release(self.folder, body))


def make_server(port, folder=DATA):
    handler = type("Handler", (Handler,), {"folder": Path(folder)})
    return ThreadingHTTPServer(("0.0.0.0", port), handler)


def main():
    make_server(int(os.environ.get("PORT", "8080"))).serve_forever()


if __name__ == "__main__":
    main()
