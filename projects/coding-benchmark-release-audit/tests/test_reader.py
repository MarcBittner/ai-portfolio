import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from releaseaudit import reader

ISSUE = ["parse_duration fails.", "Text that is not a duration must raise ValueError."]
TEST = "def test_x(m):\n    assert str(m.f()) == \"invalid duration: 'abc'\"\n"


def answer(**kw):
    return lambda *a: (json.dumps(kw), "test model")


def test_rules_look_for_the_expected_value_in_the_issue():
    out = reader.read(ISSUE, TEST, chat=None)
    assert out["source"] == "rules" and out["verdict"] == "not_found"
    pages = reader.read(["Nothing.", "It gives [[1, 2], [3, 4]]."],
                        "def test_x(m):\n    assert m.p([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]\n", chat=None)
    assert (pages["verdict"], pages["line"]) == ("stated", 2)


def test_model_answer_is_used_when_its_quote_is_really_there():
    out = reader.read(ISSUE, TEST, chat=answer(verdict="stated", line=2, quote="must raise ValueError", reason="r"))
    assert out["source"] == "model" and out["line"] == 2


@pytest.mark.parametrize("bad", [
    {"verdict": "stated", "line": 2, "quote": "must say invalid duration", "reason": "r"},
    {"verdict": "stated", "line": 9, "quote": "must raise ValueError", "reason": "r"},
    {"verdict": "maybe", "line": 1, "quote": "", "reason": "r"},
    {"verdict": "stated", "line": "two", "quote": None, "reason": "r"},
])
def test_model_answer_with_an_invented_quote_is_replaced(bad):
    out = reader.read(ISSUE, TEST, chat=answer(**bad))
    assert out["source"] == "rules" and out["note"].startswith("Model answer rejected")


def test_model_that_denies_a_stated_value_is_replaced():
    out = reader.read(["It gives [1, 2]."], "def t(m):\n    assert m.p() == [1, 2]\n",
                      chat=answer(verdict="not_stated", line=None, quote="", reason="r"))
    assert out["source"] == "rules" and out["verdict"] == "stated"


@pytest.mark.parametrize("status,body", [(500, b"no"), (200, b"not json"), (200, b"[]"),
                                         (None, b"garbage\r\n\r\n")])
def test_gateway_failure_falls_back(monkeypatch, status, body):
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            if status:
                self.send_response(status)
                self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}")
    out = reader.read(ISSUE, TEST)
    server.shutdown()
    assert out["source"] == "rules" and "did not answer" in out["note"]


def test_rules_do_not_call_a_value_that_follows_from_the_issue_unfair():
    out = reader.read(['"2h5s" must work.'], "def t(m):\n    assert m.p('2h5s') == 7205\n", chat=None)
    assert out["verdict"] == "not_found" and "may still follow" in out["reason"]


def test_model_may_say_not_stated_when_no_line_contradicts_it():
    out = reader.read(ISSUE, TEST, chat=answer(verdict="not_stated", line=None, quote="", reason="r"))
    assert out["source"] == "model" and "no line that contradicts" in out["note"]
