import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from connectorproof import main, sample
from connectorproof.main import MAX_BODY, create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "index.html").write_text("page")
    return TestClient(create_app(tmp_path))


def case(spec):
    first, second = sample.build()
    return {"first": first, "second": second, "spec": spec}


def test_page_and_health(client, tmp_path):
    assert client.get("/health").status_code == 200
    assert client.get("/").text == "page"
    assert TestClient(create_app(tmp_path / "none")).get("/health").status_code == 409


def test_handover_only_after_the_proof(client, spec, good):
    refused = client.post("/api/handover", json=case(spec))
    assert refused.status_code == 409
    notes = client.post("/api/handover", json=case(good)).json()["notes"]
    assert "Run 1: 118 rows, 118 tickets opened." in notes
    assert "Run 2: 97 rows, 5 opened, 8 closed, 18 left open" in notes
    assert "BLOCKER = critical" in notes


def test_keys_and_proof(client, spec, good):
    assert client.post("/api/prove", json=case(good)).json()["ok"]
    assert client.post("/api/keys", json=case(spec)).json()["keys"][0]["moved"] == 0


def test_the_connector_file_is_never_cached(client):
    r = client.get("/api/connector")
    assert r.headers["cache-control"] == "private, no-store"
    assert "connector.py" in r.headers["content-disposition"]
    assert "def plan(" in r.text


def test_faults_are_said_in_words(client, spec):
    cut = {**case(spec), "second": '{"issues": ['}
    r = client.post("/api/prove", json=cut)
    assert (r.status_code, r.json()["error"][:14]) == (422, "Second export:")
    assert client.post("/api/prove", json={"first": "x"}).status_code == 422
    assert client.post("/api/prove", json=case({**spec, "missing": "maybe"})).status_code == 422
    big = client.post("/api/propose", content=b"x", headers={"content-length": str(MAX_BODY + 1)})
    assert (big.status_code, "6 MB" in big.json()["error"]) == (413, True)


def test_two_visitors_do_not_meet(client, spec, good):
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda i: client.post("/api/prove", json=case(good if i % 2 else spec)).json()["failed"], range(16)))
    assert got == [4, 0] * 8


def test_large_requests_take_turns(client, spec, monkeypatch):
    """Together they would need more memory than the container has."""
    now, most = [], []

    def slow(*_):
        now.append(1)
        most.append(len(now))
        time.sleep(0.1)
        now.pop()
        return {}

    monkeypatch.setattr(main.prove, "prove", slow)
    big = {**case(spec), "first": "[" + " " * (MAX_BODY * 2 // 3) + "]"}
    with ThreadPoolExecutor(4) as pool:
        assert [r.status_code for r in pool.map(lambda _: client.post("/api/prove", json=big), range(4))] == [200] * 4
    assert max(most) == 1
    monkeypatch.setattr(main, "WAIT_SECONDS", 0)
    with ThreadPoolExecutor(4) as pool:
        codes = [r.status_code for r in pool.map(lambda _: client.post("/api/prove", json=big), range(4))]
    assert set(codes) == {200, 503}


def test_a_wrong_address_leads_to_the_page(client):
    r = client.get("/nothing", follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (307, "/")
    assert client.get("/api/nothing").status_code == 404


def test_an_unreadable_number_is_said_in_words(client):
    r = client.post("/api/propose", json={"first": '[{"rule": ' + "9" * 5000 + "}]"})
    assert (r.status_code, "First export" in r.json()["error"]) == (422, True)


@pytest.mark.parametrize("raw", ["[" + "[]," * 400_000 + "[]]", "a,b\n" + "1,\n" * 200_000])
def test_a_file_of_countless_tiny_values_is_refused_before_it_is_read(client, monkeypatch, raw):
    monkeypatch.setattr(main.engine, "read_export", lambda _: pytest.fail("was read"))
    r = client.post("/api/propose", json={"first": raw})
    assert (r.status_code, "too many" in r.json()["error"]) == (422, True)
