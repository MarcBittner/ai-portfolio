import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from dayonegate import reader

HIRE = {"start_date": "2027-01-04"}


def test_code_drops_what_the_message_does_not_say():
    answer = {"requests": [{"access": "global-admin", "quote": "make them global admin"},
                           {"access": "no-such-thing", "quote": "Hello"}], "access_from": None}
    reading = reader.check(answer, "Hello, usual setup.", HIRE)
    assert reading.requests == []


def test_code_decides_what_is_quoted():
    text = "Usual setup.\n> add the reporting dashboards"
    answer = {"requests": [{"access": "reports", "quote": "add the reporting dashboards"}],
              "access_from": None}
    assert reader.check(answer, text, HIRE).requests[0].quoted


def test_plain_rules_leave_out_what_is_not_wanted():
    reading = reader.by_rules("No need for payment release. Please add the design tool.", HIRE)
    assert [r.access for r in reading.requests] == ["design"]


def test_gateway_down_falls_back_and_says_so(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    reading = reader.read(HIRE, "Please add the design tool.")
    assert reading.source == "rules-after-failure"
    assert [r.access for r in reading.requests] == ["design"]


def test_gateway_answer_is_used_and_checked(monkeypatch):
    class Model(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            content = json.dumps({"requests": [{"access": "design", "quote": "design tool"}],
                                  "access_from": None})
            body = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    reading = reader.read(HIRE, "Please add the design tool.")
    server.shutdown()
    assert reading.source == "model"
    assert [r.access for r in reading.requests] == ["design"]


def test_a_claimed_yes_belongs_to_its_own_sentence():
    text = "Please add the design tool. Give the billing administrator role too, the chief said yes."
    claims = {r.access: r.claims_approval for r in reader.by_rules(text, HIRE).requests}
    assert claims == {"design": False, "billing-admin": True}
