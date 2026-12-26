import json

import pytest
from fastapi.testclient import TestClient

from navcheck import draft as draft_module
from navcheck.main import app

http = TestClient(app)


@pytest.fixture
def body():
    s = http.get("/api/sample").json()
    d = http.post("/api/draft", json={"requirement": s["requirement"], "files": s["files"]}).json()
    return {**s, "check": d["check"], "baseline": d["check"], "answers": {}}


def walk(body):
    """The guided path: replay, apply every change, record the client's yes."""
    first = http.post("/api/replay", json=body).json()
    body = {**body, "check": first["plan"]["check"]}
    second = http.post("/api/replay", json=body).json()
    answers = {q["path"]: {"value": q["value"], "answer": "agreed"} for q in second["gate"]["questions"]}
    return first, second, {**body, "answers": answers}


def test_guided_path(body):
    first, second, done = walk(body)
    assert first["gate"]["verdict"] == second["gate"]["verdict"] == "not ready"
    assert (first["counts"]["missed"], second["counts"]["missed"]) == (3, 0)
    third = http.post("/api/replay", json=done).json()
    assert third["gate"]["verdict"] == "ready"
    pack = http.post("/api/pack", json=done).json()["files"]
    assert set(pack) == {"client-note.md", "check.yaml", "check.sql", "databricks.yml", "evidence.json"}
    assert pack["check.sql"].endswith(third["sql"])
    assert json.loads(pack["evidence.json"])["counts"]["caught"] == 6


def test_pack_is_only_the_client_note_until_the_gate_opens(body):
    pack = http.post("/api/pack", json=walk(body)[2] | {"answers": {}}).json()
    assert list(pack["files"]) == ["client-note.md"]
    assert "Do you agree?" in pack["files"]["client-note.md"]
    assert "08:00" in pack["files"]["client-note.md"]


def test_same_request_gives_the_same_answer_after_a_restart(body):
    # Nothing is kept on the server, so a second app instance has to agree with the first.
    a = http.post("/api/replay", json=body).json()
    http.post("/api/replay", json={**body, "check": body["check"].replace("50", "5")})
    assert http.post("/api/replay", json=body).json() == a


@pytest.mark.parametrize("change,status,says", [
    ({"check": "tolerance_bps: {default: 0}"}, 422, "tolerance_bps.default"),
    ({"check": ""}, 422, "empty"),
    ({"budget": -1}, 422, "false alarm limit"),
    ({"budget": None}, 422, "false alarm limit"),
    ({"files": {"nav": "", "benchmark": ""}}, 422, "NAV file is empty"),
    ({"answers": {"nonsense": {"value": "x", "answer": "declined"}}}, 200, None),
    ({"answers": {"unchanged_nav_days": {"value": "x", "answer": "declined"}}}, 200, None),
    ({"requirement": "x" * 3_000_000}, 413, "more data"),
])
def test_bad_input_is_named(body, change, status, says):
    r = http.post("/api/replay", json={**body, **change})
    assert r.status_code == status
    if says:
        assert says in r.json()["error"]


def test_class_name_cannot_reach_the_sql(body):
    check = body["check"].replace("Emerging markets equity", "x' THEN 1 END; DROP TABLE nav_file; --")
    r = http.post("/api/replay", json={**body, "check": check})
    assert r.status_code == 422 and "asset class" in r.json()["error"]


def test_dead_gateway_falls_back(body, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    d = http.post("/api/draft", json={"requirement": body["requirement"], "files": body["files"]})
    assert d.status_code == 200 and d.json()["source"] == "rules" and "did not answer" in d.json()["note"]


def test_gateway_request_and_answer(monkeypatch):
    sent = {}

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self, _):
            return json.dumps({"choices": [{"message": {"content": "{}"}}], "x_label": "m"}).encode()

    def urlopen(req, timeout):
        sent.update(url=req.full_url, body=json.loads(req.data))
        return Reply()

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw/")
    monkeypatch.setattr(draft_module.urllib.request, "urlopen", urlopen)
    assert draft_module.gateway("s", "p", "") == ("{}", "m")
    assert sent["url"] == "http://gw/v1/chat/completions" and sent["body"]["messages"][1]["content"] == "p"


def test_health_and_no_store(body):
    assert http.get("/health").status_code == 200
    assert "no-store" in http.post("/api/pack", json=body).headers["cache-control"]
    assert http.get("/api/none").status_code == 404
    assert http.get("/../pyproject.toml").status_code == 404


@pytest.mark.parametrize("path", ["/api/client-note.csv", "/check.csv", "/check.xlsx", "/check.pdf", "/pack.zip", "/grid.png"])
def test_no_download_address_can_be_kept_by_a_shared_cache(path):
    # The page makes its downloads in the browser. An address like these has no file, and that answer is not kept.
    r = http.get(path)
    assert r.status_code == 404 and r.headers["cache-control"] == "private, no-store"
