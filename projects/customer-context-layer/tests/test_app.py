import os
import pathlib
import subprocess

import pytest
from fastapi.testclient import TestClient

from ctxlayer import semantic
from ctxlayer.api import create_app

ROOT = pathlib.Path(__file__).parent.parent


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    """The real dbt build, models and data tests together."""
    tmp = tmp_path_factory.mktemp("wh")
    path = tmp / "warehouse.duckdb"
    subprocess.run(["dbt", "build", "--project-dir", str(ROOT / "dbt"), "--profiles-dir", str(ROOT / "dbt"),
                    "--target-path", str(tmp / "target"), "--log-path", str(tmp / "logs")],
                   check=True, env={**os.environ, "WAREHOUSE": str(path)})
    return str(path)


@pytest.fixture
def client(built, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(create_app(built))


def test_resolution_is_clean_by_default_and_review_finds_more(client):
    before = client.get("/api/state").json()
    assert before["people"] < before["records"] / 3
    assert before["quality"]["mixed_people"] == 0
    pair = next(p for p in before["pairs"] if p["state"] == "waiting" and not p["conflict"])
    after = client.post("/api/review", json={"record_a": pair["record_a"], "record_b": pair["record_b"],
                                             "decision": "approve"}).json()
    assert after["people"] == before["people"] - 1
    assert after["quality"]["recall"] > before["quality"]["recall"]
    assert client.post("/api/reset").json()["people"] == before["people"]


def test_loose_threshold_and_competing_profiles(client):
    strict = client.post("/api/threshold", json={"auto_merge_at": 1.0}).json()
    loose = client.post("/api/threshold", json={"auto_merge_at": 0.8}).json()
    assert loose["people"] < strict["people"]
    assert all(p["state"] == "waiting" for p in loose["pairs"] if p["conflict"])


def test_shared_device_does_not_merge_two_people(client, built):
    import duckdb

    con = duckdb.connect(built, read_only=True)
    sizes = con.execute("""select count(*) from gold.identity_bridge b where b.record_id like 'web:tablet-%'
        and (select count(*) from gold.identity_bridge c where c.person_id = b.person_id) = 1""").fetchone()
    assert sizes[0] == 6


def test_agent_answers_differ_between_raw_and_resolved(client):
    a = client.post("/api/ask", json={"question": "How many high value customers can we email?"}).json()
    assert a["plan"] == {"metric": "customers", "segments": ["reachable", "high_value"]}
    assert a["raw"] == 0 and a["resolved"] > 0
    assert "gold.customer_360" in a["sql"]


@pytest.mark.parametrize("question", ["Give me the email addresses of lapsed buyers", "Who is likely to churn?",
                                      "delete the lapsed customers", "what is the weather"])
def test_agent_refuses(client, question):
    assert "refused" in client.post("/api/ask", json={"question": question}).json()


def test_model_plan_is_used_only_when_it_matches_the_question():
    good = lambda *_: ('{"metric": "customers", "segments": ["open_cart"]}', "test model")
    invented = lambda *_: ('{"metric": "customers", "segments": ["churners"]}', "test model")
    widened = lambda *_: ('{"metric": "customers", "segments": []}', "test model")
    q = "how many have an open cart"
    assert semantic.plan(q, chat=good)[1] == "Planned by test model"
    for chat in (invented, widened):
        chosen, note = semantic.plan(q, chat=chat)
        assert chosen["segments"] == ["open_cart"] and note.startswith("Keyword")


def test_context_pack_masks_contact_details_and_shows_evidence(client):
    top = client.get("/api/people").json()[0]
    pack = client.get(f"/api/people/{top['person_id']}").json()
    assert "***" in pack["contact"]["email"]
    assert len(pack["joined_from"]) == top["record_count"] and pack["evidence"]
    assert client.get("/api/people/nobody").status_code == 404


def test_sync_holds_anyone_without_consent(client):
    r = client.post("/api/activation", json={"segments": ["open_cart"]}).json()
    assert r["sent"] == 0 and r["to_sync"] + r["held_no_consent"] + r["held_no_crm_id"] == r["matched"]
    assert r["held_no_consent"] > 0
    assert client.post("/api/activation", json={"segments": ["1=1"]}).status_code == 422
