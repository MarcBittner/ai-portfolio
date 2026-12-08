import pytest
from fastapi.testclient import TestClient

from llmtrace.api import app

client = TestClient(app)


def test_health_providers_prompts():
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["docs"] == 10 and h["questions"] == 14
    p = client.get("/providers").json()
    assert p["available"]["offline"] is True and p["list_price_reference"]
    pr = client.get("/prompts").json()
    assert {(x["task"], x["version"]) for x in pr["prompts"]} == {
        ("summarize", "v1"), ("summarize", "v2"), ("rag", "v1"), ("rag", "v2")}


def test_run_then_list_then_detail():
    r = client.post("/run", json={"task": "rag", "prompt_version": "v2",
                                  "question_id": "q02"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["retrieved"][0] == "d01" and 0 < body["f1"] <= 1
    tid = body["trace_id"]
    lst = client.get("/traces").json()
    assert lst["traces"][0]["trace_id"] == tid and lst["stats"]["n_traces"] == 1
    d = client.get(f"/traces/{tid}").json()
    assert d["n_spans"] == 4 and len(d["spans"]) == 4
    root = d["spans"][0]
    assert root["parent_id"] is None and root["offset_ms"] == 0
    chat = [s for s in d["spans"] if s["name"].startswith("chat")]
    assert len(chat) == 2 and all(s["input_tokens"] > 0 for s in chat)


def test_free_text_summarize_and_question():
    r = client.post("/run", json={"task": "summarize",
                                  "text": "Alpha is big. Beta is small."})
    assert r.status_code == 200 and r.json()["f1"] is None
    r = client.post("/run", json={"task": "rag",
                                  "question": "when is the garden planted?"})
    assert r.status_code == 200


def test_compare_returns_both_versions_and_records_eval_traces():
    r = client.post("/compare", json={"task": "summarize"})
    assert r.status_code == 200
    c = r.json()
    assert [v["version"] for v in c["versions"]] == ["v1", "v2"]
    assert c["versions"][1]["f1"] > c["versions"][0]["f1"]
    lst = client.get("/traces").json()["traces"]
    assert len(lst) == 20 and all(t["eval"] for t in lst)
    assert client.get("/traces?include_eval=false").json()["traces"] == []


def test_export_download_and_single_trace():
    r = client.post("/run", json={"task": "summarize", "doc_id": "d01"})
    tid = r.json()["trace_id"]
    e = client.get("/traces/export")
    assert e.status_code == 200
    assert "attachment" in e.headers["content-disposition"]
    assert e.json()["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert client.get(f"/traces/export?trace_id={tid}").status_code == 200
    assert client.get("/traces/export?trace_id=" + "0" * 32).status_code == 404


def test_index_served():
    r = client.get("/")
    assert r.status_code == 200 and "llm-trace" in r.text


@pytest.mark.parametrize("path", ["/traces/zzz", "/traces/" + "g" * 32])
def test_bad_trace_id_is_422(path):
    assert client.get(path).status_code == 422


def test_unknown_trace_is_404():
    assert client.get("/traces/" + "a" * 32).status_code == 404
