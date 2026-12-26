import csv
import io
import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from pilotgate import model
from pilotgate.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def start():
    return client.get("/api/sample").json()


def body(s, **kw):
    return {"sheet": s["sheet"], "letters": s["letters"], **kw}


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_read_then_judge(start):
    a = client.post("/api/read", json=body(start)).json()
    assert a["by"] == "rules" and len(a["answers"]) == 48
    r = client.post("/api/judge", json={"letters": start["letters"], "answers": a["answers"], "inputs": start["inputs"]})
    assert r.json()["gate"]["status"] == "not_yet"
    assert r.headers["cache-control"] == "private, no-store"


def test_model_not_connected_says_so_and_still_answers(start):
    a = client.post("/api/read", json=body(start, reader="model")).json()
    assert a["by"] == "rules" and "No model is connected" in a["notice"] and len(a["answers"]) == 48


def test_dead_gateway_falls_back(start, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/read", json=body(start, reader="model"))
    assert r.status_code == 200 and r.json()["by"] == "rules" and "did not give a usable answer" in r.json()["notice"]


def test_model_answers_are_checked(start, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")

    def fake(url, json=None, **_):
        assert url == "http://gateway.test/v1/chat/completions"
        ids = [__import__("json").loads(line) for line in json["messages"][0]["content"].splitlines() if line.startswith('{"id"')]
        rows = [{"id": x["id"], "route": "error", "quote": "Loan" if x["id"] != "P02" else "made up"} for x in ids]
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "model": "stub-1", "choices": [{"message": {"content": __import__("json").dumps(rows)}}]})

    monkeypatch.setattr(model.httpx, "post", fake)
    out = client.post("/api/read", json=body(start, reader="model")).json()
    assert (out["by"], out["label"]) == ("model", "stub-1")
    routes = {a["id"]: a["route"] for a in out["answers"]}
    assert routes["P01"] == "error" and routes["P02"] == "person"


@pytest.mark.parametrize("content", ["I cannot help with that.", None, "[]"])
def test_useless_model_text_falls_back(start, monkeypatch, content):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(model.httpx, "post", lambda url, **_: httpx.Response(
        200, request=httpx.Request("POST", url), json={"choices": [{"message": {"content": content}}]}))
    assert client.post("/api/read", json=body(start, reader="model")).json()["by"] == "rules"


def test_pasted_answers(start):
    text = json.dumps([{"id": "P01", "route": "error", "quote": "late fee"}])
    a = client.post("/api/read", json=body(start, reader="paste", pasted=text)).json()["answers"]
    assert a[0]["route"] == "error" and a[1]["route"] == "person"
    for bad in ("", "hello", '[{"id":"zz","route":"error","quote":"x"}]', "[" * 5000 + "]" * 5000):
        r = client.post("/api/read", json=body(start, reader="paste", pasted=bad))
        assert r.status_code == 422 and len(r.json()["detail"]) < 200


def test_own_letters_are_split_by_type():
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(["ID", "Type", "Text", "Words"])
    for n in range(4):
        w.writerow([f"e{n}", "notice of error", 'You, sir, "lost" my check', "lost"])
        w.writerow([f"g{n}", "ordinary", "Hello", ""])
    w.writerow(["e0", "error", "again", ""])
    w.writerow(["x", "loan", "again", ""])
    r = client.post("/api/letters", json={"text": f.getvalue()}).json()
    sets = {(x["truth"], x["set"]): 0 for x in r["letters"]}
    for x in r["letters"]:
        sets[(x["truth"], x["set"])] += 1
    assert sets == {("error", "practice"): 2, ("error", "held"): 2, ("general", "practice"): 2, ("general", "held"): 2}
    assert len(r["problems"]) == 2 and "repeats the id e0" in r["problems"][0]
    fresh = client.post("/api/letters", json={"text": f.getvalue(), "held_only": True}).json()
    assert {x["set"] for x in fresh["letters"]} == {"held"}


@pytest.mark.parametrize("text", ["", "a,b\n1,2", "id,type,text", "id,type,text\n1,error", "id,type,text,received\n1,error,x,soon"])
def test_bad_letters_get_a_plain_sentence(text):
    r = client.post("/api/letters", json={"text": text})
    assert r.status_code == 422 and r.json()["detail"].endswith(".")


def test_bad_numbers_name_the_field(start):
    a = client.post("/api/read", json=body(start)).json()["answers"]
    for change, word in (({"volume": 0}, "Letters a month"), ({"rate": None}, "Cost of an hour"),
                         ({"share_error": 60, "share_info": 60}, "more than 100%")):
        r = client.post("/api/judge", json={"letters": start["letters"], "answers": a, "inputs": {**start["inputs"], **change}})
        assert r.status_code == 422 and word in r.json()["detail"]


def test_too_large_a_body_is_refused():
    assert client.post("/api/letters", content=b"x" * 1_600_000).status_code == 413


def test_playbook_carries_the_decision_the_numbers_and_the_prompt(start):
    a = client.post("/api/read", json=body(start)).json()["answers"]
    r = client.post("/api/playbook", json=body(start, answers=a, inputs=start["inputs"])).json()["text"]
    assert r.startswith("# Borrower letter sorting: Not yet")
    assert "Before it goes live" in r and "Answer with a JSON array only" in r
    held = [x["text"][:40] for x in start["letters"] if x["set"] == "held"]
    assert not any(h in r for h in held)


def test_deadlines_refuse_a_bad_date():
    assert client.get("/api/deadlines", params={"clock": "error", "received": "2026-02-31"}).status_code == 422
    assert client.get("/api/deadlines", params={"clock": "error", "received": "2026-02-09"}).json()[0]["due"] == "2026-02-17"


def test_unknown_api_address_is_a_404():
    assert client.get("/api/nothing").status_code == 404


def test_many_misses_and_a_strict_limit_are_judged_quickly(start):
    letters = [{**start["letters"][0], "id": str(n), "set": "held"} for n in range(200)]
    answers = [{"id": str(n), "route": "general"} for n in range(200)]
    began = time.monotonic()
    r = client.post("/api/judge", json={"letters": letters, "answers": answers, "inputs": {**start["inputs"], "tolerance_pct": 1}})
    assert r.status_code == 200 and r.json()["need_total"] > 20_000
    assert time.monotonic() - began < 2


def test_a_quote_that_never_closes_gets_a_plain_sentence(start):
    long = "x" * 200_000
    for r in (client.post("/api/letters", json={"text": f'id,type,text\n1,error,"{long}'}),
              client.post("/api/read", json=body(start, reader="paste", pasted=f'id,route,quote\n1,error,"{long}'))):
        assert r.status_code == 422 and "quotation mark" in r.json()["detail"]


@pytest.mark.parametrize("ext", ["csv", "xlsx", "pdf", "zip", "png"])
def test_a_file_address_is_never_answered_with_the_page_or_kept(ext):
    r = client.get(f"/letters.{ext}")
    assert r.status_code == 404 and r.headers["cache-control"] == "private, no-store"


def test_playbook_says_when_no_model_was_tested(start):
    a = client.post("/api/read", json=body(start)).json()["answers"]
    book = lambda **kw: client.post("/api/playbook", json=body(start, answers=a, inputs=start["inputs"], **kw)).json()["text"]  # noqa: E731
    assert "No AI model read these letters" in book()
    assert "No AI model read these letters" not in book(by="stub-1", reader="model")
