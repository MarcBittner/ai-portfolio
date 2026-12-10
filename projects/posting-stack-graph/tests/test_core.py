import sqlite3

import pytest
from fastapi.testclient import TestClient

from stackgraph import api, data, extract, ingest, queries


@pytest.fixture(scope="module")
def db_file(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("db") / "g.db")
    data.build(path, posts=1500)
    return path


def test_aliases_normalise_and_lookalikes_are_rejected():
    text = "Our go-to-market team uses SFDC. You react quickly. We write Golang against Postgres."
    found, rejected = extract.technologies(text)
    assert [h["name"] for h in found] == ["Salesforce", "Go", "PostgreSQL"]
    assert {r["name"] for r in rejected} == {"Go", "React"}


def test_real_name_survives_next_to_a_lookalike():
    found, _ = extract.technologies("Own the go-to-market API, written in Go.")
    assert [h["name"] for h in found] == ["Go"]


def test_project_signals():
    kinds = {s["kind"] for s in extract.signals("We are migrating our systems to AWS and shipping LLM-powered search.")}
    assert kinds == {"genai", "cloud_migration"}


def test_a_claim_without_a_quote_is_reported_as_dropped():
    kept, dropped = extract.verify({"technologies": [{"name": "Python", "quote": ""}]}, "We love Python.")
    assert not kept and dropped[0]["reason"] == "no quote given"


def test_model_claims_need_a_real_quote():
    text = "We love Python. You react quickly."
    reply = (
        'Sure: {"technologies":[{"name":"Python","quote":"We love Python"},{"name":"Kubernetes","quote":"we run K8s"},'
        '{"name":"React","quote":"You react quickly"},{"name":"AWS","quote":"We love Python"}],"projects":[]}'
    )
    kept, dropped = extract.verify(extract.parse_reply(reply), text)
    assert [c["name"] for c in kept] == ["Python"]
    assert {c["name"] for c in dropped} == {"Kubernetes", "React", "AWS"}


@pytest.mark.parametrize("signal", queries.KINDS)
def test_rollup_matches_raw_join(db_file, signal):
    db = sqlite3.connect(db_file)
    result = queries.compare(db, signal)
    assert result["identical"] and result["rows"] > 0


def test_every_count_opens_its_evidence(db_file):
    db = sqlite3.connect(db_file)
    account = queries.overview(db, "genai")["accounts"][0]
    chip = account["stack"][0]
    ev = queries.evidence(db, "genai", account["id"], chip["tech"])
    assert ev["total"] == chip["posts"]
    for post in ev["posts"]:
        assert post["body"][post["start"] : post["stop"]] == post["as_written"]


def test_only_the_healthy_batch_is_published():
    assert ingest.run("healthy")["published"]
    for scenario in set(ingest.SCENARIOS) - {"healthy"}:
        assert not ingest.run(scenario)["published"], scenario


def test_api(db_file, monkeypatch):
    monkeypatch.setenv("DB_PATH", db_file)
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client = TestClient(api.app)
    assert client.get("/health").json()["ok"]
    assert client.get("/api/overview?signal=nope").status_code == 400
    assert client.get("/api/overview?signal=all&tech=Python").json()["accounts"]
    body = client.post("/api/extract", json={"text": "We use Python and Postgres."}).json()
    assert len(body["rules"]["technologies"]) == 2 and body["ai"]["error"]
