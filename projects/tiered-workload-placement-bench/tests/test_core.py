import pytest
from fastapi.testclient import TestClient

from tierbench import api, memo
from tierbench.bench import WORKLOADS, interference, measure
from tierbench.place import cost_per_1m, place
from tierbench.tiers import Tiers


@pytest.fixture(scope="module")
def tiers(tmp_path_factory):
    return Tiers(str(tmp_path_factory.mktemp("tb")))


def fake(point=(1, 2, 3), heavy_p50=(300, 80, 400), pen=2.0):
    lat = {}
    for w in WORKLOADS:
        if w.key in ("rollup", "export"):
            p = heavy_p50
        else:
            p = (w.slo_ms / 2, w.slo_ms / 4, w.slo_ms / 3) if w.key != "point" else point
        names = ("sor", "serving", "batch")
        lat[w.key] = {t: {"p50": v, "p95": v * 1.2, "n": 5} for t, v in zip(names, p, strict=True)}
    iso = {t: {"alone_p95": 1.0, "loaded_p95": pen, "penalty": pen}
           for t in ("sor", "serving", "batch")}
    iso["batch"]["penalty"] = 1.0
    return {"rows": 10, "latency": lat, "isolation": iso}


def test_real_engines_agree_and_measure(tiers):
    lat = measure(tiers)
    assert set(lat) == {w.key for w in WORKLOADS}
    assert all(m["p95"] >= m["p50"] > 0 for tier in lat.values() for m in tier.values())
    sql = "SELECT count(*), round(sum(amount), 2) FROM events"
    a, b, c = (tiers.connect(t).run(sql) for t in ("sor", "serving", "batch"))
    assert a[0][0] == b[0][0] == c[0][0] == 3000
    assert a[0][1] == pytest.approx(b[0][1]) == pytest.approx(c[0][1])


def test_interference_reports_penalty(tiers):
    r = interference(tiers, "serving", aggressors=1)
    assert r["alone_p95"] > 0 and r["penalty"] > 0


def test_heavy_scans_leave_shared_tiers_when_interference_is_high():
    rows = {r["key"]: r for r in place(fake())}
    assert rows["export"]["heavy"] and rows["export"]["tier"] == "batch"
    assert "slows light queries" in next(o for o in rows["export"]["options"]
                                         if o["tier"] == "serving")["why_not"]


def test_tight_target_moves_choice_and_unmet_is_flagged():
    base = {r["key"]: r for r in place(fake())}
    assert base["dashboard"]["verdict"] == "meets target"
    tight = {r["key"]: r for r in place(fake(), {"dashboard": 0.1})}
    assert tight["dashboard"]["verdict"].startswith("no tier meets")


def test_cost_rises_with_rate():
    assert cost_per_1m(10, "serving") > cost_per_1m(10, "batch")


def test_memo_rejects_invented_numbers():
    rep = fake()
    rows = place(rep)
    good = " ".join(f"{r['name']} p95 {r['chosen']['p95']} ms." for r in rows)
    assert memo.check(good, rep, rows) == []
    assert any("no p95" in p for p in memo.check("Everything is fast.", rep, rows))
    assert memo.check("Dashboards run in 4242.5 ms.", rep, rows)


def test_classify_falls_back_to_keywords(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = memo.classify("nightly export of features for model training")
    assert r["key"] == "export" and r["source"] == "keywords"


def test_api_flow(tiers, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.STATE.update(tiers=tiers, report=fake())
    c = TestClient(api.app)
    assert c.get("/api/report").json()["placement"]
    assert c.post("/api/place", json={"slo": {"nope": 1}}).status_code == 422
    assert c.post("/api/place", json={"slo": {"dashboard": 50}}).status_code == 200
    m = c.post("/api/memo", json={}).json()
    assert m["source"] == "code" and "unavailable" in m["note"]
    d = c.post("/api/describe", json={"text": "latest feed for one customer"}).json()
    assert d["row"]["key"] == "recent"
