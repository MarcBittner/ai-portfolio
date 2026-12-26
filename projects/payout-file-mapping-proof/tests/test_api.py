import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from fileproof import model, parse
from fileproof.main import app

client = TestClient(app)
quiet = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def files():
    return client.get("/api/sample").json()["files"]


def opened(file, **kw):
    return client.post("/api/open", json={"file": file, **kw}).json()


def model_says(monkeypatch, content):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/")
    sent = []

    def post(url, json=None, **_):
        sent.append((url, json["messages"][0]["content"]))
        return httpx.Response(200, request=httpx.Request("POST", url), json={"model": "stub", "choices": [{"message": {"content": content}}]})

    monkeypatch.setattr(model.httpx, "post", post)
    return sent


def test_health():
    assert client.get("/health").status_code == 200


def test_the_model_sees_shapes_and_no_value(files, monkeypatch):
    sent = model_says(monkeypatch, json.dumps({"id": "Vorgang", "amount": "Betrag"}))
    got = opened(files[0], ask_model=True)
    assert sent[0][0] == "http://gateway.test/v1/chat/completions"
    for value in ("70412", "15723", "Atelier", "Zahlung", "B-8121"):
        assert value not in sent[0][1]
    assert "99.99.9999" in sent[0][1]
    assert got["by"] == "model" and got["reading"]["columns"]["currency"] == "Whg" and "word list added" in got["note"]


def test_a_wrong_column_from_the_model_is_refused(files, monkeypatch):
    model_says(monkeypatch, json.dumps({"id": "Vorgang", "amount": "Haendler", "currency": "Waehrung", "fee": "Vorgang"}))
    got = opened(files[0], ask_model=True)
    assert len(got["refused"]) == 3 and got["reading"]["columns"]["amount"] == "Betrag"


@pytest.mark.parametrize("content", ["sorry", "{}", "[1]", None, '{"amount": 5}'])
def test_useless_answers_fall_back(files, monkeypatch, content):
    model_says(monkeypatch, content)
    got = opened(files[0], ask_model=True)
    assert got["by"] == "rules" and "word list" in got["note"]


def test_dead_and_missing_model(files, monkeypatch):
    assert "No AI model" in opened(files[0], ask_model=True)["note"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    got = opened(files[0], ask_model=True)
    assert got["by"] == "rules" and "did not answer" in got["note"]


def test_load_is_refused_until_the_totals_close_and_the_client_has_answered(files):
    r = opened(files[0])["reading"]
    bad = client.post("/api/load", json={"file": files[0], "reading": r})
    assert bad.status_code == 409 and "do not match" in bad.json()["detail"]
    found = client.post("/api/search", json={"file": files[0], "reading": r}).json()
    assert "Transaction 70442" in found["question"] and "Transaction 70443" in found["question"]
    r = found["found"][0]["reading"]
    ask = client.post("/api/load", json={"file": files[0], "reading": r})
    assert ask.status_code == 409 and "Ask the client" in ask.json()["detail"]
    ok = client.post("/api/load", json={"file": files[0], "reading": {**r, "confirmed": True}})
    assert ok.json()["posted"] == 31 and ok.headers["cache-control"] == "private, no-store"


def test_an_unproven_earlier_load_is_not_believed(files):
    r = opened(files[0])["reading"]
    got = client.post("/api/check", json={"loads": [{**files[0], "reading": r}], "file": files[1], "reading": opened(files[1])["reading"]})
    assert got.status_code == 409


def test_contract_names_the_state(files):
    r = opened(files[0])["reading"]
    c = json.loads(client.post("/api/contract", json={"file": files[0], "reading": r}).json()["text"])
    assert c["state"] == "off" and c["totals_closed"] == "0 of 6" and c["confirmed_by_client"] is False


@pytest.mark.parametrize("text", ["", "a", "a,b", "a,b\n1,2,3", 'a,b\n"1,2', "a,b\n\n1,2", "\x00,b\n1,2"])
def test_broken_files_get_a_sentence(text, files):
    r = client.post("/api/open", json={"file": {**files[0], "text": text}})
    assert r.status_code == 422 or r.json()["reading"]["columns"] == {}
    if r.status_code == 422:
        assert r.json()["detail"].endswith(".")


@pytest.mark.parametrize("advice,word", [("", "empty"), ("date,total\n1,2", "currency"), ("date,currency,total\n1.4.26,EUR,1", "line 2"),
                                         ("date,currency,total\n2026-04-01,XXX,1", "no currency"),
                                         ("date,currency,total\n2026-04-01,JPY,1.5", "no amount")])
def test_broken_advice_names_the_line(files, advice, word):
    r = client.post("/api/open", json={"file": {**files[0], "advice": advice}})
    assert r.status_code == 422 and word in r.json()["detail"]


def test_a_column_that_is_not_there(files):
    r = opened(files[0])["reading"]
    r["columns"]["amount"] = "Nope"
    got = client.post("/api/check", json={"file": files[0], "reading": r})
    assert got.status_code == 422 and "Nope" in got.json()["detail"]


def test_the_largest_file_is_searched_in_time():
    lines = [f"{n},O{n % 2000},2026-04-01,{'refund' if n % 9 == 0 else 'sale'},EUR,{1000 + n},{n % 40},"
             f"{'declined' if n % 50 == 0 else 'settled'}"
             for n in range(parse.MAX_ROWS)]
    f = {"name": "big", "text": "id,ref,date,type,ccy,amount,fee,status\n" + "\n".join(lines), "advice": "date,currency,total\n2026-04-01,EUR,1.00"}
    r = opened(f)["reading"]
    start = time.monotonic()
    assert client.post("/api/search", json={"file": f, "reading": r}).json()["found"] == []
    assert time.monotonic() - start < 15


@pytest.mark.parametrize("path", ["/x.csv", "/x.pdf", "/docs/x.png"])
def test_a_missing_file_is_a_404_that_nobody_caches(path):
    r = client.get(path)
    assert r.status_code == 404 and r.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("path", ["a" * 5000, "%00", "a%00b", "%ff", "..%2f..%2fpyproject.toml", "api/" + "x" * 5000])
def test_a_strange_address_is_no_server_error(path):
    r = client.get("/" + path)
    assert r.status_code in (200, 404) and "setuptools" not in r.text


@pytest.mark.parametrize("amount", ["9" * 30, "9223372036854775807", "9" * 300, "\ud800", "-", "1e5"])
def test_strange_amounts_are_named_not_a_crash(files, amount):
    row = f"id,date,currency,amount\n1,2026-04-01,EUR,{amount}\n2,2026-04-01,EUR,{amount}"
    body = json.dumps({"loads": [], "file": {"name": "x", "text": row, "advice": f"date,currency,total\n2026-04-01,EUR,{amount}"}, "reading": {
        "columns": {"id": "id", "date": "date", "currency": "currency", "amount": "amount"}, "decimal": ".", "date_order": "ymd", "unit": "major",
        "sign": "written", "fee": "ignore", "rows": "all", "repeats": "keep"}})
    for path in ("open", "check", "search", "load", "contract"):
        r = quiet.post(f"/api/{path}", content=body, headers={"content-type": "application/json"})
        assert r.status_code in (200, 409, 422), (path, r.text[:200])
