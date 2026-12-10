import pytest
from fastapi.testclient import TestClient

from collector.api import app
from collector.evaluate import evaluate
from collector.pipeline import Collector, schedule
from collector.repair import model_map, propose


def broken(sid, *faults):
    c = Collector()
    c.faults[sid] = set(faults)
    c.run_cycle()
    return c


def test_healthy_cycles_load_new_rows_and_absorb_overlap():
    c = Collector()
    c.run_cycle()
    q = c.quality("notices")
    assert (q["records"], q["duplicates_absorbed"], q["completeness"], q["provenance"]) == (16, 8, 100, 100)


def test_layout_change_is_held_then_replayed_without_loss():
    c = broken("notices", "renamed", "dates")
    assert not c.last["notices"]["ok"] and c.quality("notices")["records"] == 12
    p = propose(c, "notices", use_model=False)
    replay = c.approve("notices", p["proposal"]["spec"])
    assert replay["new"] == 4 and replay["duplicate"] == 8
    assert c.quality("notices")["correctness"] == 100


def test_silent_unit_change_is_caught_and_never_loaded():
    c = broken("registry", "thousands")
    assert [x["name"] for x in c.last["registry"]["checks"] if not x["ok"]] == ["agrees"]
    assert c.naive_wrong["registry"] == 12
    assert propose(c, "registry", use_model=False)["proposal"]["spec"]["scale"] == 1000


def test_partial_batch_waits_for_backfill():
    c = broken("warnings", "partial")
    assert propose(c, "warnings")["action"] == "wait"
    assert c.backfill() == {"backfilled": ["warnings"]}
    assert c.quality("warnings")["completeness"] == 100 and not c.held("warnings")


def test_rate_limit_and_expired_token_recover_by_retry():
    c = broken("tenders", "rate_limit", "auth")
    assert c.last["tenders"]["ok"]
    assert any("429" in t for t in c.last["tenders"]["trail"]) and any("401" in t for t in c.last["tenders"]["trail"])


def test_captcha_is_escalated():
    c = broken("notices", "captcha")
    assert propose(c, "notices")["action"] == "escalate"


def test_replaying_twice_changes_nothing():
    c = Collector()
    c.run_cycle()
    r = c.replay_all()
    assert (r["new"], r["updated"]) == (0, 0) and r["checksum_before"] == r["checksum_after"]


def test_approval_rechecks_the_extractor():
    c = broken("registry", "thousands")
    with pytest.raises(ValueError):
        c.approve("registry", dict(c.active("registry")))


def test_model_answer_naming_unknown_columns_is_discarded(monkeypatch):
    monkeypatch.setattr("collector.repair.gateway_chat", lambda *a, **k: {
        "text": "key=nope\ntitle=a\nplace=b\nobserved=c\nvalue=d", "label": "m", "tier": 1, "ms": 1})
    mapping, note = model_map({c: ["x"] for c in "abcde"}, "v")
    assert mapping is None and "discarded" in note


def test_schedule_respects_rate_limits():
    assert all(r["every_min"] >= r["rate_floor_min"] for r in schedule())


def test_eval_passes_with_no_wrong_rows():
    r = evaluate()
    assert (r["passed"], r["wrong_rows"]) == (r["total"], 0), [c for c in r["cases"] if not c["passed"]]


def test_guided_path_over_http():
    api, h = TestClient(app), {"x-session": "t"}
    assert api.get("/health").json() == {"ok": True}
    s = api.post("/api/change", headers=h).json()
    assert s["repair_queue"] == ["warnings", "notices", "registry"]
    assert api.post("/api/approve/notices", headers=h).status_code == 409
    for sid in ("notices", "registry"):
        assert api.post(f"/api/propose/{sid}", headers=h).json()["action"] == "approve"
        assert api.post(f"/api/approve/{sid}", headers=h).status_code == 200
    assert api.post("/api/backfill", headers=h).json()["state"]["repair_queue"] == []
    r = api.post("/api/replay", headers=h).json()["replay"]
    assert r["checksum_before"] == r["checksum_after"]
