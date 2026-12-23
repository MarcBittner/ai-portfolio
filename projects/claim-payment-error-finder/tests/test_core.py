import pytest
from fastapi.testclient import TestClient

from payerrors import api, sql
from payerrors.build import build
from payerrors.note import hold_notice


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    folder = tmp_path_factory.mktemp("data")
    build(folder, per_month=900)
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATA_DIR", str(folder))
        mp.delenv("LLM_GATEWAY_URL", raising=False)
        api.store.cache_clear()
        yield TestClient(api.app)
    api.store.cache_clear()


def test_model_beats_edits_on_unseen_months(client):
    model, edits = client.get("/api/check?capacity=60").json()["compare"]
    assert model["dollars"] > edits["dollars"]
    assert model["hit_rate"] > edits["hit_rate"]


def test_held_batch_has_no_answers_in_the_database(client):
    out = client.post("/api/sql", json={"sql": "SELECT COUNT(*) FROM audit a JOIN claims c USING (claim_id) WHERE c.month = 12"}).json()
    assert out["rows"] == [[0]]


def test_hold_and_reset(client):
    top = client.get("/api/queue").json()["rows"][0]
    detail = client.get(f"/api/claims/{top['claim_id']}").json()
    assert detail["reasons"]
    client.post(f"/api/claims/{top['claim_id']}/decision", json={"action": "stop"})
    assert client.get("/api/queue").json()["stopped"]["claims"] == 1
    client.post("/api/reset")
    assert client.get("/api/queue").json()["stopped"]["claims"] == 0


def test_leakage_adds_up(client):
    total = client.get("/api/leakage").json()["total"]
    assert 0 < total["avoidable"] <= total["overpaid"]
    assert abs(total["leak"] - total["fees"] - total["never"]) <= 5


def test_every_saved_query_runs(client):
    for q in client.get("/api/sql/saved").json():
        assert client.post("/api/sql", json={"sql": q["sql"]}).status_code == 200, q["name"]


@pytest.mark.parametrize("query", ["DELETE FROM claims", "ATTACH ':memory:' AS x", "SELECT 1; DROP TABLE claims",
                                   "PRAGMA table_info(claims)",
                                   "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM r) SELECT SUM(n) FROM r"])
def test_query_box_only_reads(client, query):
    assert client.post("/api/sql", json={"sql": query}).status_code == 422
    assert sql.run_readonly(api.store().db, "SELECT COUNT(*) FROM claims")["rows"][0][0] > 0


def test_bad_drafts_fall_back_to_standard_wording():
    claim = {"claim_id": "CL-1", "description": "Knee arthroscopy", "service_date": "2026-12-02", "paid": 1450.0, "edits": []}
    bad = hold_notice(claim, chat=lambda s, p: ("Claim CL-1 for $9,999.00: send the record.", "m"))
    assert bad["source"].startswith("Standard") and "did not match" in bad["checked"]
    good = hold_notice(claim, chat=lambda s, p: ("Claim CL-1 ($1,450.00) is held. Please send the record.", "m"))
    assert good["source"] == "m"
