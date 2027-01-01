import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from claimtrace import extract
from claimtrace.pages import Page, Word


def test_a_live_gateway_is_used_and_its_answer_still_has_to_pass_the_check(monkeypatch):
    answer = {"facts": [{"field": "deposit_paid", "value": "9.00", "page": 1, "quote": "made up"}]}

    class Gateway(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"choices": [{"message": {"content": "```json\n" + json.dumps(answer) + "\n```"}}]})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}/v1")
    extract._cache.clear()
    got, who = extract.answer_for("case-x", "deposit", [Page([Word("x", 100, (0, 0, 1, 1), 0)], b"", "t")])
    server.shutdown()
    server.server_close()
    extract._cache.clear()
    assert got == answer and who == "a live model through the gateway"


def test_broken_answers_become_no_facts():
    for text in ("", "no json here", "[1, 2]", "{broken"):
        assert extract.parse_answer(text) == {}
