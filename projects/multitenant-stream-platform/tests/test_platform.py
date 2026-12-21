from fastapi.testclient import TestClient

from stream_platform import engine, fit, iac
from stream_platform.api import app


def test_crash_recovery_matches_clean_run():
    r = engine.recovery_demo(7, 230, 50)
    assert r["identical"]
    assert r["crashed"]["restores"] == 1 and r["crashed"]["replayed"] == 30
    assert r["crashed"]["duplicates_suppressed"] > 0


def test_no_checkpoint_replays_from_start():
    r = engine.recovery_demo(7, 230, 400)
    assert r["crashed"]["replayed"] == 230 and r["identical"]


def test_late_events_are_dropped_not_counted():
    ev = [{"offset": i, "tenant": "t", "key": "k", "ts": 100 + i, "value": 1} for i in range(5)]
    ev.append({"offset": 5, "tenant": "t", "key": "k", "ts": 2, "value": 9})
    out = engine.run(ev, 50)
    assert out["late_dropped"] == 1 and all(v[1] != 9 for v in out["results"].values())


def test_isolation_protects_neighbours():
    on = {r["tenant"]: r for r in engine.capacity_sim(400, True)["tenants"]}
    off = {r["tenant"]: r for r in engine.capacity_sim(400, False)["tenants"]}
    assert not on["orders"]["page"] and not on["live-bids"]["page"] and on["ml-features"]["page"]
    assert off["orders"]["page"] and off["live-bids"]["page"]


def test_quiet_load_pages_nobody():
    assert engine.capacity_sim(30, True)["paged"] == []


def test_plan_flags_sample():
    p = iac.plan(iac.SAMPLE)
    rules = {(f["tenant"], f["rule"]) for f in p["findings"]}
    assert ("ml-features", "rpo-exceeded") in rules and ("ml-features", "no-alarm") in rules and not p["apply"]


def test_plan_oversubscribed_and_clean():
    big = iac.SAMPLE.replace("task_slots          = 16", "task_slots          = 40")
    assert any(f["rule"] == "slots-oversubscribed" for f in iac.plan(big)["findings"])
    ok = 'tenant "a" {\n task_slots = 4\n checkpoint_interval = 60\n state_backend = "rocksdb"\n alarm = true\n}'
    assert iac.plan(ok)["apply"]


def test_fit_verdicts():
    assert fit.decide({"stateful": True, "event_time": True, "exactly_once": True})["verdict"] == "use-flink"
    assert fit.decide({"simple_transform": True, "hourly_ok": True})["verdict"] == "do-not-use-flink"


def test_api_roundtrip():
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    assert c.get("/").status_code == 200
    assert c.post("/api/recovery", json={}).json()["identical"]
    assert c.post("/api/capacity", json={"burst": 400, "isolation": False}).json()["paged"]
    assert c.post("/api/plan", json=c.get("/api/sample-manifest").json()).json()["apply"] is False
    assert c.post("/api/fit", json={"traits": {"stateful": True, "event_time": True}}).status_code == 200
