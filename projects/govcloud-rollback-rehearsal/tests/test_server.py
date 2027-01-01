import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from rehearsal_host import main, model

ASK = {"tables": "CREATE TABLE t (a int);", "migrations": "ALTER TABLE t RENAME a TO b;",
       "running_queries": "", "candidate_queries": ""}


@pytest.fixture(autouse=True)
def dist(tmp_path, monkeypatch):
    for name in ("LLM_GATEWAY_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<p>page</p>")
    (tmp_path / "assets" / "x.wasm").write_bytes(b"plain")
    (tmp_path / "assets" / "x.wasm.gz").write_bytes(b"packed")
    (tmp_path.parent / "secret.txt").write_text("secret")
    monkeypatch.setattr(main, "DIST", tmp_path)


@pytest.fixture
def client():
    return TestClient(main.app)


@pytest.fixture
def gateway(monkeypatch):
    seen = {}
    answer = {"status": 200, "content": json.dumps({"expand": "SELECT 1;", "contract": ""}), "extra": {"x_label": "test model"}}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["body"] = json.loads(self.rfile.read(int(self.headers["content-length"])))
            seen["headers"] = dict(self.headers)
            self.send_response(answer["status"])
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": answer["content"]}}], **answer["extra"]}).encode())

        def log_message(self, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    yield answer, seen
    srv.shutdown()


def test_health_and_page(client):
    assert client.get("/health").json() == {"status": "ok"}
    r = client.get("/")
    assert r.text == "<p>page</p>" and "connect-src 'self'" in r.headers["content-security-policy"]


def test_the_engine_is_sent_packed_only_to_browsers_that_take_it(client):
    r = client.get("/assets/x.wasm", headers={"accept-encoding": "identity"})
    assert r.content == b"plain" and r.headers["content-type"] == "application/wasm"
    with client.stream("GET", "/assets/x.wasm", headers={"accept-encoding": "gzip"}) as r:
        assert r.headers["content-encoding"] == "gzip" and b"".join(r.iter_raw()) == b"packed"


@pytest.mark.parametrize("path", ["/nope", "/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt",
                                  "/assets/x.wasm.gz", "/assets", "//etc/passwd"])
def test_nothing_outside_the_built_page_is_served(client, path):
    assert client.get(path).status_code == 404


def test_without_a_model_the_answer_says_so(client):
    r = client.post("/api/rewrite", json=ASK)
    assert r.status_code == 200 and r.json() == {"source": "none", "reason": "no model is connected"}
    assert r.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("url", ["http://127.0.0.1:9", "nonsense", "http://[bad"])
def test_a_dead_address_is_not_an_error_page(client, monkeypatch, url):
    monkeypatch.setenv("LLM_GATEWAY_URL", url)
    r = client.post("/api/rewrite", json=ASK)
    assert r.status_code == 200 and r.json()["source"] == "none"


def test_a_model_answer_is_passed_on_with_its_name(client, gateway, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "m1")
    answer, seen = gateway
    answer["content"] = "Here you are:\n```json\n" + answer["content"] + "\n```"
    assert client.post("/api/rewrite", json=ASK).json() == {
        "source": "model", "expand": "SELECT 1;", "contract": "", "label": "test model"}
    assert seen["body"]["model"] == "m1" and ASK["migrations"] in seen["body"]["messages"][1]["content"]


@pytest.mark.parametrize("change", [{"status": 500}, {"content": "sorry"}, {"content": '{"expand": 1}'}, {"content": None},
                                    {"content": '{"expand": " ", "contract": ""}'}, {"extra": {"x_tier": "offline"}}])
def test_bad_model_answers_become_no_model(client, gateway, change):
    gateway[0].update(change)
    assert client.post("/api/rewrite", json=ASK).json()["source"] == "none"


def test_a_full_queue_does_not_wait(client, gateway, monkeypatch):
    monkeypatch.setattr(model, "_slots", threading.BoundedSemaphore(1))
    model._slots.acquire()
    assert "busy" in client.post("/api/rewrite", json=ASK).json()["reason"]


def test_limits(client):
    assert client.post("/api/rewrite", json={**ASK, "migrations": "x" * 20_001}).status_code == 422
    assert client.post("/api/rewrite", json={**ASK, "tables": "x" * 300_000}).status_code == 422
    assert client.post("/api/rewrite", content=b"{").status_code == 422
