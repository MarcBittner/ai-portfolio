import json
import time

import pytest
from fastapi.testclient import TestClient

from answergate.main import app
from answergate.sample import CASES, DOCS, NEWEST

client = TestClient(app, raise_server_exceptions=False)
CASE = CASES[0]
PAIR = {"question": CASE["question"], "a": CASE["a"], "b": CASE["b"], "as_of": NEWEST}
SCORES = {"A": {"accuracy": 2, "usefulness": 3}, "B": {"accuracy": 5, "usefulness": 5}}


def test_refused_label_then_saved_label_then_export():
    r = client.post("/api/label", json={"label": PAIR | {"choice": "A", "scores": SCORES}})
    assert r.status_code == 409 and r.json()["blocks"][0]["rule"] == "exposed_answer"
    r = client.post("/api/label", json={"label": PAIR | {"choice": "B", "scores": SCORES}})
    assert r.status_code == 200
    old = client.get("/api/sample").json()["labels"][0]
    out = client.post("/api/export", json={"labels": [r.json()["label"], old]}).json()
    assert [x["chosen"] for x in out["rows"]] == [CASE["b"]] and [h["id"] for h in out["held_back"]] == [old["id"]]


def test_sample_label_is_stale_and_can_be_pinned():
    old = client.get("/api/sample").json()["labels"][0]
    assert client.post("/api/recheck", json={"labels": [old]}).json()[0]["holds"] is False
    assert client.post("/api/recheck", json={"labels": [old | {"pinned": True}]}).json()[0]["holds"] is True


def test_own_sources_replace_the_sample():
    text = json.dumps(DOCS[0])
    overview = client.post("/api/sources", json={"sources_text": text}).json()
    assert overview["newest"] == "2026-05-11"
    r = client.post("/api/check", json={"pair": PAIR | {"a": "Upgrade to 7.4.2."}, "sources_text": text}).json()
    assert r["answers"]["A"]["findings"][0]["verdict"] == "agree"
    old = client.get("/api/sample").json()["labels"][0]
    lost = client.post("/api/recheck", json={"labels": [old], "sources_text": json.dumps(DOCS[2])}).json()[0]
    assert not lost["holds"] and "NV-2026-014" in lost["why"]


@pytest.mark.parametrize(
    "text, says",
    [
        ("", "no source document"),
        ("{", "not valid JSON near line 1"),
        ("[1]", "Source document 1"),
        ('{"a": 1}', "not a CSAF"),
        ('{"document": 5}', "tracking.id"),
        ('{"document": {"tracking": {"id": "X"}}}', "needs a date"),
        ('{"vulnerabilities": [{"cveID": "CVE-2026-1", "dateAdded": "soon"}]}', "needs a date"),
        ("[" * 5000, "not valid JSON"),
        ('{"document": {"tracking": {"id": "\\ud800"}}}', "cannot be read"),
    ],
)
def test_bad_sources_get_a_reason(text, says):
    r = client.post("/api/sources", json={"sources_text": text})
    assert r.status_code == 422 and says in r.json()["detail"]


@pytest.mark.parametrize("change", [{"as_of": "soon"}, {"as_of": "20260601"}, {"question": ""}, {"a": "x" * 12_001}, {"a": None}])
def test_bad_pairs_are_refused(change):
    r = client.post("/api/check", json={"pair": PAIR | change})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_an_empty_answer_can_be_checked_but_not_labelled():
    r = client.post("/api/check", json={"pair": PAIR | {"b": ""}})
    assert r.status_code == 200 and r.json()["advice"]["choice"] is None
    assert client.post("/api/label", json={"label": PAIR | {"b": " ", "choice": "A", "scores": SCORES}}).status_code == 422


@pytest.mark.parametrize(
    "unit",
    [
        "sessions ",
        "fixed in ",
        "7.4.2 ",
        "upgrade to ",
        "exploit ",
        "if ",
        "T1190 (",
        "CVE-2026-990014 in ",
        "9" * 50 + ".1 ",
        "you are ",
        "- a:\n",
        "Persistence: ",
        "*",
        "no ",
        "no exploit, ",
        "due June 1 ",
    ],
)
def test_hostile_text_is_answered_quickly(unit):
    text = (unit * 12_000)[:12_000]
    start = time.monotonic()
    r = client.post("/api/check", json={"pair": PAIR | {"a": text, "b": text}})
    assert r.status_code == 200 and time.monotonic() - start < 4


def test_health():
    assert client.get("/health").json() == {"status": "ok"}
