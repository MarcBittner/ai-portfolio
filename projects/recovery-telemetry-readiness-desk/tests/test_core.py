from fastapi.testclient import TestClient

from readiness import ingest, score
from readiness.api import app
from readiness.vendors import ASSETS, TRUTH


def test_pulls_every_record_through_paging_auth_and_rate_limit():
    r = ingest.run()
    assert r["records"] == {"backup": 10, "hypervisor": 9, "edr": 10}
    ev = " ".join(e["event"] for e in r["log"])
    assert "token expired" in ev and "429" in ev and r["waited_s"] > 0


def test_schema_drift_gives_same_assets():
    a, b = ingest.run(False)["assets"], ingest.run(True)["assets"]
    assert a == b
    assert any("schema change" in e["event"] for e in ingest.run(True)["log"])


def test_scores_match_ground_truth():
    res = score.readiness(ingest.run()["assets"])
    by = {a["name"]: a for a in res["assets"]}
    assert by["sql-core-01"]["status"] == "ready"
    assert by["sql-core-02"]["status"] == "at risk"
    assert by["app-billing-01"]["status"] == "not recoverable"
    assert by["web-edge-01"]["status"] == "at risk" and len(by["web-edge-01"]["issues"]) == 2
    assert by["hv-host-07"]["issues"] == ["no hypervisor snapshot record"]
    assert len(by) == len(ASSETS) == len(TRUTH)


def test_restore_order_respects_dependencies():
    order = score.restore_order(set())
    wave = {o["name"]: o["wave"] for o in order}
    for n, _t, _s, deps in ASSETS:
        assert all(wave[d] < wave[n] for d in deps)


def test_api():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert c.get("/api/readiness?drift=true").json()["summary"]["total"] == 10
    assert c.get("/").status_code == 200
