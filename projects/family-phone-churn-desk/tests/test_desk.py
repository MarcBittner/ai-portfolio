from fastapi.testclient import TestClient

from famchurn import analysis, seed
from famchurn.api import app, wh
from famchurn.warehouse import LAST_MONTH, build

client = TestClient(app)


def rates():
    return {n["key"]: n["rate"] for n in analysis.numbers(wh)}


def test_dashboards_disagree_and_bridge_adds_up():
    wh.reset()
    assert len({round(v, 3) for v in rates().values()}) == 4
    steps = analysis.bridge(wh)
    assert sum(s["value"] for s in steps[:-1]) == steps[-1]["value"]
    assert steps[-1]["value"] == analysis.numbers(wh)[0]["lost"]
    assert all(s["value"] < 0 for s in steps[1:-1])


def test_pause_plan_change_and_return_are_not_churn():
    subs = [("A1", "a@x.com", "plus", "2026-05-01", "2026-11-03", "pause", 1),
            ("B1", "b@x.com", "plus", "2026-05-01", "2026-11-03", "plan_change", 1),
            ("B2", "b@x.com", "essential", "2026-11-03", None, None, 1),
            ("C1", "c@x.com", "plus", "2026-05-01", "2026-11-28", "payment_failed", 1),
            ("C2", "c@x.com", "plus", "2026-12-05", None, None, 1),
            ("D1", "d@x.com", "plus", "2026-05-01", "2026-11-03", "customer_cancel", 1)]
    data = {k: [] for k in seed.generate()} | {"billing_subscriptions": subs}
    con, report = build(data)
    assert report["published"]
    lost = con.execute("select family from fct_family_months where churned and month = $m", {"m": LAST_MONTH}).fetchall()
    assert lost == [("d@x.com",)]


def test_split_by_group_adds_up_to_the_change():
    wh.reset()
    for dimension in analysis.DIMENSIONS:
        w = analysis.why(wh, dimension)
        assert abs(sum(s["mix"] + s["within"] for s in w["segments"]) - (w["rate"] - w["prior_rate"])) < 1e-9


def test_slow_setup_is_the_finding():
    wh.reset()
    w = analysis.why(wh, "activation")
    top = max(w["segments"], key=lambda s: s["mix"] + s["within"])
    assert w["rate"] > w["prior_rate"] and top["segment"] == "after 7 days"
    assert any("after 7 days" in t and "clearly above" in t for t in w["can"])


def test_half_finished_export_is_blocked_and_numbers_hold():
    client.post("/api/reset")
    before = rates()
    after = client.post("/api/run?broken=true").json()
    last = after["runs"][0]
    failing = {c["name"] for c in last["checks"] if c["failing"] and c["severity"] == "block"}
    assert not last["published"] and failing == {"billing_unique_id", "billing_subscriptions_volume"}
    assert rates() == before
    assert client.post("/api/run").json()["runs"][0]["published"]


def test_pages_and_errors():
    wh.reset()
    assert client.get("/health").status_code == 200
    assert "three churn numbers" in client.get("/").text
    name = analysis.bridge(wh)[-1]["examples"][0]
    assert client.get(f"/api/family/{name}").json()[-1]["outcome"] == "churned"
    assert client.get("/api/why/password").status_code == 404
    assert client.get("/api/family/nobody").status_code == 404
