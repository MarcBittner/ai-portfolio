import json
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from openvisits import agent
from openvisits.main import MAX_BODY, create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "assets" / "a.js").write_text("1")
    agent.reset()
    return TestClient(create_app(tmp_path))


@pytest.fixture
def gateway(monkeypatch):
    """A real HTTP server in the place of the model."""
    seen, reply = [], {"status": 200, "content": ""}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            body = json.dumps({"choices": [{"message": {"content": reply["content"]}}]}).encode()
            self.send_response(reply["status"])
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("LLM_API_KEY", "k")
    yield seen, reply
    server.shutdown()


def week(client, **more):
    return {**client.get("/api/sample").json(), **more}


def after(client, state, path, **more):
    r = client.post(path, json={"state": state, **more} if more else state)
    assert r.status_code == 200, r.text
    return r.json(), {**state, "log": state["log"] + r.json()["steps"]}


def test_health_page_and_headers(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert client.get("/nowhere").status_code == 404


def test_health_before_the_page_is_built(tmp_path):
    c = TestClient(create_app(tmp_path / "none"))
    assert c.get("/health").status_code == 200 and c.get("/").status_code == 404


def test_a_week_without_a_model(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    sent, s = after(client, week(client), "/api/send", everyone=False)
    assert len(sent["steps"][0]["ids"]) == 16 and sent["board"]["pending"]
    assert client.post("/api/send", json={"state": s}).status_code == 422
    got, s = after(client, s, "/api/replies")
    assert (got["source"], got["why"]) == ("rules", "No model is connected.")
    assert got["board"] == client.post("/api/board", json=s).json()
    assert sum(t["urgent"] for t in got["board"]["talks"]) == 1


def test_a_reply_of_the_visitor(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    sent, s = after(client, week(client), "/api/send", everyone=False)
    who = sent["steps"][0]["ids"][0]
    got, s = after(client, s, "/api/read", id=who, text="Wednesday afternoon please")
    assert got["steps"][0]["result"] == "booked" and got["steps"][0]["say"].startswith("You are booked for Wed 12-4")
    got, s = after(client, s, "/api/read", id=who, text="now I smell gas")
    talk = next(t for t in got["board"]["talks"] if t["id"] == who)
    assert got["steps"][0]["urgent"] and (talk["status"], talk["visit"]) == ("person", "Wed 12-4")
    assert client.post("/api/read", json={"state": s, "id": "nobody", "text": "hi"}).status_code == 422


def test_the_model_reads_and_the_code_checks(client, gateway):
    seen, reply = gateway
    sent, s = after(client, week(client), "/api/send", everyone=False)
    who = sent["steps"][0]["ids"][0]
    reply["content"] = json.dumps({"replies": [{"id": who, "intent": "visit", "day": "Wed", "part": "afternoon", "quote": "hump day arvo"}]})
    got, _ = after(client, s, "/api/read", id=who, text="hump day arvo")
    assert got["source"] == "model" and got["steps"][0]["result"] == "booked"
    got, _ = after(client, s, "/api/read", id=who, text="hump day arvo, i smell gas")
    assert got["steps"][0]["result"] == "person" and "overruled" in got["steps"][0]["note"]
    path, headers, body = seen[0]
    assert path == "/v1/chat/completions" and headers["Authorization"] == "Bearer k"
    assert "hump day arvo" in body["messages"][1]["content"] and "Sato" not in str(body)


@pytest.mark.parametrize("status,content,why", [
    (500, "", "did not answer"), (200, "sorry", "could not be read"), (200, '{"replies": [{"id": "X"}]}', "read none"), (200, '{"replies": 5}', "could not be read"),
])
def test_a_failing_model_leaves_the_rules(client, gateway, status, content, why):
    _, reply = gateway
    reply.update(status=status, content=content)
    sent, s = after(client, week(client), "/api/send", everyone=False)
    got, _ = after(client, s, "/api/replies")
    assert got["source"] == "rules" and why in got["why"]


def test_a_model_that_does_not_answer_is_left_alone_for_a_minute(client, gateway):
    seen, reply = gateway
    reply["status"] = 500
    assert [agent.read({"a": "x"})[1] for _ in range(4)] == ["The model did not answer."] * 4 and len(seen) == 1


def test_the_hourly_share_of_model_calls(client, gateway, monkeypatch):
    seen, reply = gateway
    monkeypatch.setattr(agent, "MAX_CALLS_PER_HOUR", 1)
    reply["content"] = '{"replies": []}'
    agent.read({"a": "x"})
    assert agent.read({"a": "x"})[1].startswith("The model has had") and len(seen) == 1


def test_wrong_input_in_words(client):
    s = week(client)
    for more, why in [({"customers": "x"}, "no column"), ({"rules": {**s["rules"], "limit_percent": 0}}, "limit_percent"),
                      ({"log": [{"kind": "wave", "ids": ["Q"]}]}, "Step 1"), ({"log": [{"kind": "dance"}]}, "log.0.kind"),
                      ({"rules": {**s["rules"], "keep": {"heating": -1}}}, "keep")]:
        r = client.post("/api/board", json={**s, **more})
        assert r.status_code == 422 and why in r.json()["detail"], r.text
    assert client.post("/api/board", content=b"x" * (MAX_BODY + 1)).status_code == 413


def test_many_visitors_at_once_do_not_mix(client):
    s = week(client)
    want = [client.post("/api/board", json={**s, "rules": {**s["rules"], "limit_percent": p}}).json() for p in (5, 30)]
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda n: client.post("/api/board", json={**s, "rules": {**s["rules"], "limit_percent": (5, 30)[n % 2]}}).json(), range(24)))
    assert all(g == want[n % 2] for n, g in enumerate(got)) and want[0] != want[1]
