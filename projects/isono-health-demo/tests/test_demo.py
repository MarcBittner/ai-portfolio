import base64
import re

import pytest
from fastapi.testclient import TestClient

from isono_health import pipeline
from isono_health.api import SESSIONS, app

client = TestClient(app)
RAD = "dr.lindqvist"


@pytest.fixture
def h(request):
    key = f"t-{request.node.name}"
    SESSIONS.pop(key, None)
    return {"X-Session": key, "X-User": RAD}


def state(h):
    return client.get("/api/state", headers=h).json()


def scan(h, sid):
    return client.get(f"/api/scans/{sid}", headers=h).json()


def test_health_and_page_has_three_screens():
    assert client.get("/health").status_code == 200
    html = client.get("/").text
    for tab in ("pipeline", "viewer", "ops"):
        assert f'data-tab="{tab}"' in html
    assert "synthetic" in html.lower()
    assert "Independent portfolio demo built for iSono Health; not affiliated with iSono Health and not their product." in html


def test_seed_matches_spec(h):
    s = state(h)
    assert s["scan_count"] == 30
    assert len(s["clinics"]) == 3 and len(s["users"]) == 4
    assert len({u["role"] for u in s["users"].values()}) == 4
    statuses = [x["status"] for x in s["scans"]]
    assert statuses.count("queued") == 3 and statuses.count("dead_letter") == 1
    assert s["clinics"]["lakeview"]["online"] is False


def test_corrupt_chunk_is_retried_and_scan_reaches_indexed(h):
    r = client.post("/api/clinics/northgate/scan", json={"fault": "corrupt_chunk"}, headers=h).json()
    assert r["indexed"] is True
    assert any("rejected (attempt 1)" in line for line in r["log"])
    assert any("accepted on attempt 2" in line for line in r["log"])
    d = scan(h, r["scan"]["id"])
    assert d["status"] == "indexed" and all(v for v in d["stages"].values())
    kinds = [e["kind"] for e in d["events"]]
    assert "chunk_rejected" in kinds and kinds[-1] == "indexed"


def test_persistent_corruption_dead_letters_then_requeue_recovers(h):
    before = state(h)["slo"]
    r = client.post("/api/clinics/northgate/scan", json={"fault": "corrupt_always"}, headers=h).json()
    sid = r["scan"]["id"]
    assert r["scan"]["status"] == "dead_letter" and sid in state(h)["dead_letter"]
    assert state(h)["slo"]["bad"] == before["bad"] + 1
    denied = client.post(f"/api/scans/{sid}/requeue", headers={**h, "X-User": "kim.frontdesk"})
    assert denied.status_code == 403
    ok = client.post(f"/api/scans/{sid}/requeue", headers=h).json()
    assert ok["indexed"] is True and sid not in state(h)["dead_letter"]


def test_duplicate_upload_leaves_scan_count_unchanged(h):
    r = client.post("/api/clinics/riverside/scan", json={"fault": "duplicate"}, headers=h).json()
    dup = r["duplicate_pass"]
    assert dup["duplicate"] is True
    assert dup["scans_before"] == dup["scans_after"] == 31
    assert state(h)["scan_count"] == 31 and state(h)["duplicates_ignored"] >= 1


def test_offline_mid_upload_resumes_from_last_chunk(h):
    r = client.post("/api/clinics/northgate/scan", json={"fault": "offline_mid_upload"}, headers=h).json()
    sid = r["scan"]["id"]
    assert r["scan"]["status"] == "interrupted" and state(h)["clinics"]["northgate"]["online"] is False
    stored = scan(h, sid)["chunks_stored"]
    assert stored == [0, 1, 2, 3]
    up = client.post("/api/clinics/northgate/online", json={"online": True}, headers=h).json()
    mine = next(u for u in up["uploads"] if u["scan"] == sid)
    assert mine["resumed_from"] == 4 and mine["indexed"] is True
    assert scan(h, sid)["chunks_stored"] == list(range(8))


def test_bringing_offline_device_online_uploads_its_queue(h):
    up = client.post("/api/clinics/lakeview/online", json={"online": True}, headers=h).json()
    assert [u["scan"] for u in up["uploads"]] == ["SCN-0026", "SCN-0027", "SCN-0028"]
    assert all(u["indexed"] for u in up["uploads"])
    assert state(h)["scan_count"] == 30


def test_upload_protocol_idempotent_by_id_and_checksum(h):
    n = 3
    sid = "SCN-9001"
    cs = pipeline.scan_checksum(sid, n)
    body = {"scan_id": sid, "clinic": "northgate", "chunks_total": n, "checksum": cs}
    assert client.post("/api/uploads", json=body, headers=h).json()["created"] is True
    assert client.post("/api/uploads", json=body, headers=h).json()["created"] is False
    assert client.post("/api/uploads", json={**body, "checksum": "0" * 64}, headers=h).status_code == 409
    bad = base64.b64encode(b"x" * 128).decode()
    r = client.put(f"/api/uploads/{sid}/chunks/0", json={"data_b64": bad, "sha256": pipeline.sha(pipeline.chunk_bytes(sid, 0))}, headers=h)
    assert r.status_code == 422
    for i in (0, 1):
        data = pipeline.chunk_bytes(sid, i)
        client.put(f"/api/uploads/{sid}/chunks/{i}", json={"data_b64": base64.b64encode(data).decode(), "sha256": pipeline.sha(data)}, headers=h)
    assert client.get(f"/api/uploads/{sid}", headers=h).json()["next_chunk"] == 2
    missing = client.post(f"/api/uploads/{sid}/complete", json={"checksum": cs}, headers=h)
    assert missing.status_code == 409 and missing.json()["missing"] == [2]
    data = pipeline.chunk_bytes(sid, 2)
    client.put(f"/api/uploads/{sid}/chunks/2", json={"data_b64": base64.b64encode(data).decode(), "sha256": pipeline.sha(data)}, headers=h)
    first = client.post(f"/api/uploads/{sid}/complete", json={"checksum": cs}, headers=h).json()
    again = client.post(f"/api/uploads/{sid}/complete", json={"checksum": cs}, headers=h).json()
    assert first["duplicate"] is False and again["duplicate"] is True
    assert first["scan_count"] == again["scan_count"] == 31


def test_front_desk_view_is_403_with_audit_row(h):
    r = client.get("/api/scans/SCN-0003/view", headers={**h, "X-User": "kim.frontdesk"})
    assert r.status_code == 403
    rows = client.get("/api/audit", headers=h).json()["rows"]
    assert rows[0]["user"] == "kim.frontdesk" and rows[0]["decision"] == "deny" and rows[0]["action"] == "view_image"


def test_clinician_limited_to_own_clinic_and_ops_cannot_view_images(h):
    own = client.get("/api/scans/SCN-0003/view", headers={**h, "X-User": "dr.rao"})
    other = client.get("/api/scans/SCN-0001/view", headers={**h, "X-User": "dr.rao"})
    ops = client.get("/api/scans/SCN-0003/view", headers={**h, "X-User": "patel.ops"})
    assert (own.status_code, other.status_code, ops.status_code) == (200, 403, 403)


def test_viewer_cache_miss_then_hit_and_audit_allow(h):
    first = client.get("/api/scans/SCN-0001/view", headers=h).json()
    second = client.get("/api/scans/SCN-0001/view", headers=h).json()
    assert first["cache_hit"] is False and first["tier"] == "coldline"
    assert second["cache_hit"] is True and second["load_ms"] < first["load_ms"]
    assert first["volume"]["size"] == 48 and first["cost_per_scan_month"] > 0
    rows = client.get("/api/audit", headers=h).json()["rows"]
    assert rows[0]["decision"] == "allow" and rows[0]["target"] == "SCN-0001"


def test_audit_log_is_closed_to_front_desk(h):
    assert client.get("/api/audit", headers={**h, "X-User": "kim.frontdesk"}).status_code == 403


def test_role_test_matrix_denies_front_desk(h):
    r = client.post("/api/role-test", headers=h).json()
    assert r["front_desk_denied"] is True and len(r["rows"]) == 20
    assert not any(x["allowed"] for x in r["rows"] if x["role"] == "front_desk")


def test_model_without_passing_eval_cannot_be_promoted(h):
    none = client.post("/api/models/v0.3/promote", headers=h)
    assert none.status_code == 409 and "no evaluation run" in none.json()["reason"]
    failing = client.post("/api/models/v0.2/promote", headers=h)
    assert failing.status_code == 409 and "sensitivity" in failing.json()["reason"]
    assert client.get("/api/models", headers=h).json()["current"] == "v0.1"
    ev = client.post("/api/models/v0.3/evaluate", headers=h).json()
    assert ev["eval"]["passed"] is True
    ok = client.post("/api/models/v0.3/promote", headers=h)
    assert ok.status_code == 200
    m = client.get("/api/models", headers=h).json()
    assert m["current"] == "v0.3" and m["versions"]["v0.1"]["stage"] == "retired"
    assert client.post("/api/models/v0.2/promote", headers={**h, "X-User": "kim.frontdesk"}).status_code == 403


def test_slo_burn_rises_with_dead_letters(h):
    a = state(h)["slo"]
    for _ in range(2):
        client.post("/api/clinics/northgate/scan", json={"fault": "corrupt_always"}, headers=h)
    b = state(h)["slo"]
    assert b["burn_rate"] > a["burn_rate"]
    assert b["paging"] is True and a["paging"] is False


def test_sessions_are_isolated(h):
    client.post("/api/clinics/northgate/scan", json={"fault": None}, headers=h)
    other = {"X-Session": h["X-Session"] + "-b"}
    assert state(h)["scan_count"] == 31 and state(other)["scan_count"] == 30
    client.post("/api/reset", headers=h)
    assert state(h)["scan_count"] == 30


def test_terraform_is_shown_and_lifecycle_matches_tiers(h):
    tf = client.get("/api/terraform").text
    for needle in ("google_cloud_run_v2_service", "google_storage_bucket", "google_pubsub_topic", "dead_letter_policy"):
        assert needle in tf
    assert f"age = {pipeline.TIER_AGE_DAYS['nearline']}" in tf
    assert f"age = {pipeline.TIER_AGE_DAYS['coldline']}" in tf


def test_no_banned_text_in_page():
    html = client.get("/").text.lower()
    for bad in ("fallback", "qwen", "small model", "localhost", "127.0.0.1", "unspl" + "ash"):
        assert bad not in html


def test_role_test_returns_denied_front_desk_rows_as_evidence(h):
    r = client.post("/api/role-test", headers=h).json()
    ev = r["front_desk_evidence"]
    assert ev and all(x["role"] == "front_desk" and x["action"] == "view_image" and not x["allowed"] for x in ev)


def test_duplicate_upload_log_is_human_readable(h):
    r = client.post("/api/clinics/riverside/scan", json={"fault": "duplicate"}, headers=h).json()
    text = "\n".join(r["log"])
    assert "duplicate=" not in text and "no new scan" in text


def test_page_uses_one_tier_term_and_labels_statuses():
    html = client.get("/").text
    assert "cold tier" not in html and "coldline tier" in html
    assert "label(s.status)" in html and "fd-try" in html


def test_walk_selectors_quote_attribute_values():
    import json
    from pathlib import Path

    walk = json.loads((Path(__file__).parent.parent / "verify-walk.json").read_text())
    for st in walk["steps"]:
        sel = st.get("selector", "")
        m = re.search(r"\[[\w-]+=([^\]]*)\]", sel)
        assert not m or m.group(1).startswith('"') or re.fullmatch(r"-?[A-Za-z_][\w-]*", m.group(1)), sel
