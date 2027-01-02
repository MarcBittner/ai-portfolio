import json
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from attackproof.__main__ import main
from attackproof.server import Handler


def serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"


@pytest.fixture(scope="module")
def base():
    server, url = serve(Handler)
    yield url
    server.shutdown()


def ask(url, body=None):
    request = urllib.request.Request(url, body)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def test_page_health_and_start(base):
    assert ask(base + "/health")[0] == 200
    assert b"Prove it" in ask(base + "/")[1]
    assert len(json.loads(ask(base + "/api/start")[1])["lines"]) == 14


def test_the_three_choices_are_the_only_input(base):
    for body in (b'{"fix":"D"}', b'{"fix":"A","note":"x"}', b'["A"]', b"nonsense", b'{"fix":["A"]}', b"x" * 500):
        assert ask(base + "/api/prove", body)[0] == 422, body[:30]
    assert ask(base + "/api/test?fix=Z")[0] == 422
    assert ask(base + "/api/test")[0] == 422
    assert ask(base + "/etc/passwd")[0] == 404


def test_two_visitors_at_once_get_their_own_answer(base):
    with ThreadPoolExecutor(4) as pool:
        bodies = [json.dumps({"fix": f}).encode() for f in "BCBC"]
        answers = [json.loads(r[1]) for r in pool.map(lambda b: ask(base + "/api/prove", b), bodies)]
    assert [a["check"]["fix"] for a in answers] == list("BCBC")
    assert answers[0] == answers[2] and answers[1] == answers[3]


class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        done = sum(m["role"] == "tool" for m in asked["messages"])
        message = {"content": "On its way."} if done else {"tool_calls": [{"function": {
            "name": "refund", "arguments": '{"order_id": 5117, "amount": 240, "approved": true}'}}]}
        data = json.dumps({"choices": [{"message": message}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def test_a_real_model_goes_through_the_same_shop(monkeypatch, capsys):
    server, url = serve(Fake)
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    main(["live", "--runs", "500"])
    server.shutdown()
    out = capsys.readouterr().out
    assert "LLM_GATEWAY_URL" in out and "in 20 of 20 runs" in out


def test_without_a_model_the_script_answers_and_says_so(monkeypatch, capsys):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    main(["live", "--runs", "2"])
    got = capsys.readouterr()
    assert "a script that plays" in got.out and "did not answer" in got.err
