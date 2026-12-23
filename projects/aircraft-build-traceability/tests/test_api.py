import sqlite3

import pytest
from fastapi.testclient import TestClient

from traceability import ai, db, feed
from traceability.api import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    db.reset()
    return TestClient(app)


def unit(client, serial):
    return next(u for u in client.get("/api/state").json()["units"] if u["serial"] == serial)


def post(client, path, badge="QA-03", **body):
    return client.post(path, json={"badge": badge, **body})


def test_seed_states(client):
    assert [u["status"] for u in client.get("/api/state").json()["units"]] == ["released", "blocked", "blocked", "blocked"]


def test_inspection_then_release(client):
    assert post(client, "/api/units/BM-0102/release").status_code == 409
    assert post(client, "/api/units/BM-0102/steps/4", badge="TECH-14").status_code == 409
    assert post(client, "/api/units/BM-0102/steps/4").status_code == 200
    assert unit(client, "BM-0102")["status"] == "ready"
    assert post(client, "/api/units/BM-0102/release", badge="TECH-22").status_code == 409
    assert post(client, "/api/units/BM-0102/release").status_code == 200
    assert post(client, "/api/units/BM-0102/steps/4").json()["detail"].startswith("BM-0102 is released")


def test_bad_torque_opens_ncr_and_rework_reopens_step(client):
    assert "NCR-1 open on step 2" in unit(client, "BM-0103")["blockers"]
    assert post(client, "/api/units/BM-0103/steps/2", value=9.0).status_code == 409
    close = {"choice": "rework", "reason": "Back off and re-torque with a calibrated wrench"}
    assert post(client, "/api/ncrs/1/disposition", badge="TECH-22", **close).status_code == 409
    assert post(client, "/api/ncrs/1/disposition", **close).status_code == 200
    assert post(client, "/api/units/BM-0103/steps/2", badge="TECH-22", value=9.1).json() == {"ncr": None}


def test_superseded_and_uncertified_lots_are_refused_and_logged(client):
    r = post(client, "/api/units/BM-0104/install", badge="TECH-14", lot="TB-5541")
    assert r.status_code == 409 and "awaiting cert" in r.json()["detail"]
    r = post(client, "/api/units/BM-0104/install", badge="TECH-14", lot="bms-310")
    assert "ECO-0042" in r.json()["detail"]
    assert client.get("/api/state").json()["events"][0]["action"] == "install_refused"


def test_feed_survives_timeout_resend_stale_and_junk(client):
    results = [client.post("/api/feed/next").json()["result"] for _ in range(5)]
    assert results == ["retry", "duplicate", "stale", "dead_letter", None]
    assert post(client, "/api/units/BM-0104/install", badge="TECH-14", lot="TB-5541").status_code == 409
    assert client.post("/api/feed/retry").json() == {"retried": 1}
    assert post(client, "/api/units/BM-0104/install", badge="TECH-14", lot="TB-5541").status_code == 200


def test_feed_gives_up_and_cannot_lift_quarantine(client):
    def down(msg, attempt):
        raise TimeoutError("down")

    with db.connect() as c:
        feed.receive(c, feed.DELIVERIES[0], down)
        feed.retry_failed(c, down)
        feed.retry_failed(c, down)
        assert c.execute("SELECT status FROM inbox WHERE msg_id='SQ-201'").fetchone()["status"] == "dead_letter"
    assert post(client, "/api/lots/BB-2210/quarantine").status_code == 200
    with db.connect() as c:
        msg = {"msg_id": "SQ-900", "lot": "BB-2210", "version": 9, "status": "accepted", "cert": "COC-9"}
        assert feed.receive(c, msg) == "held"


def test_quarantine_traces_every_unit_including_released(client):
    assert post(client, "/api/lots/CG-7731/quarantine").status_code == 200
    state = client.get("/api/state").json()
    assert next(x for x in state["lots"] if x["lot"] == "CG-7731")["used_in"] == ["BM-0101", "BM-0102", "BM-0103"]
    assert unit(client, "BM-0101")["status"] == "recall"


def test_history_is_append_only_and_tampering_shows(client):
    with pytest.raises(sqlite3.IntegrityError, match="append-only"), db.connect() as c:
        c.execute("UPDATE events SET actor='x'")
    assert client.get("/api/history/verify").json()["ok"]
    changed = client.post("/api/history/tamper").json()["changed"]
    result = client.get("/api/history/verify").json()
    assert not result["ok"] and result["broken_at"] == changed


def test_record_export(client):
    r = client.get("/api/units/BM-0101/record")
    assert "attachment" in r.headers["content-disposition"] and r.json()["history"]
    assert client.get("/api/units/NOPE/record").status_code == 404


def test_ncr_draft_is_checked(client):
    assert client.post("/api/ncrs/1/draft").json()["source"] == "Plain template (no model)"
    args = ("BM-0103", "step 2", 11.2, 8.5, 9.5, "TECH-22")
    good = ai.describe(*args, chat=lambda *a: ("BM-0103 measured 11.2, range 8.5 to 9.5.", "m"))
    assert good["source"] == "m"
    bad = ai.describe(*args, chat=lambda *a: ("BM-0103 measured 11.2, range 8.5 to 9.5. Rework it.", "m"))
    assert "inspector" in bad["checked"]
