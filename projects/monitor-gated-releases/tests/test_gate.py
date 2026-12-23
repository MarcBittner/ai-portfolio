import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import gate
import pytest


@pytest.fixture
def datadog(monkeypatch):
    monkeypatch.setenv("DD_API_KEY", "test")
    monkeypatch.setenv("DD_APP_KEY", "test")
    reply = {"body": [], "paths": []}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            reply["paths"].append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(reply["body"]).encode())

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    reply["url"] = f"http://127.0.0.1:{server.server_port}"
    yield reply
    server.shutdown()


def run(url):
    return gate.main(["--service", "account-web", "--env", "prod", "--minutes", "0", "--api-url", url])


@pytest.mark.parametrize("state,code", [("OK", 0), ("Warn", 0), ("Alert", 1), ("No Data", 1)])
def test_exit_code_follows_monitor_state(datadog, state, code):
    datadog["body"] = [{"name": "errors", "overall_state": state}]
    assert run(datadog["url"]) == code
    assert "service%3Aaccount-web%2Cenv%3Aprod" in datadog["paths"][0]


def test_no_monitor_or_no_api_is_a_failure(datadog):
    assert run(datadog["url"]) == 1
    assert run("http://127.0.0.1:1") == 1


def test_bake_keeps_watching_after_a_good_first_check():
    answers = iter([[{"name": "a", "overall_state": "OK"}], [{"name": "a", "overall_state": "Alert"}]])
    assert gate.bake(lambda: next(answers), 2, 60, sleep=lambda _: None) == "a is Alert"
