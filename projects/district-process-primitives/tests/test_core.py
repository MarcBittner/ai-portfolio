from fastapi.testclient import TestClient

from procbench import core, data
from procbench.api import app

client = TestClient(app)
REQS = data.requests()
ROWS = core.classify(REQS)
CRUFT = {r["key"] for r in ROWS if r["kind"] == "cruft"}


def test_dropping_only_cruft_changes_nobody():
    res = core.replay(CRUFT, REQS)
    assert len(CRUFT) >= 5 and res["changed"] == 0 and res["requests"] == 5 * len(REQS)


def test_step_without_a_citation_that_changes_pay_is_not_cruft():
    assert {r["key"] for r in ROWS if r["kind"] == "unwritten"} == {"brook:duplicate", "dune:duplicate"}
    res = core.replay({"brook:duplicate"}, REQS)
    assert res["over"] > 0 and res["money"] > 0


def test_dropping_a_rate_leaves_people_unpaid():
    res = core.replay({"cedar:rate"}, REQS)
    assert res["not_paid"] > 0 and res["short"] > 0 and res["by_district"]["Alder Valley"] == 0


def test_dropping_an_overtime_rule_shorts_pay():
    assert core.replay({"elm:overtime"}, REQS)["short"] > 0


def test_template_separates_settings_from_local_steps():
    shapes = {t["primitive"]: t["shape"] for t in core.template(ROWS, CRUFT)}
    assert shapes["rate"] == "setting" and shapes["overtime"] == "same" and shapes["cabinet"] == "local" and "copy" not in shapes and "notice" not in shapes


def test_decisions_move_with_the_bar():
    verdicts = [p["verdict"] for p in core.decide(60, 2, 2.0)]
    assert verdicts == ["Graduate", "Keep in sandbox", "Sunset", "Keep in sandbox"]
    assert core.decide(100, 5, 2.0)[0]["verdict"] == "Keep in sandbox"


def test_api():
    assert client.get("/health").json() == {"ok": True} and "Guided tour" in client.get("/").text
    s = client.get("/api/setup").json()
    r = client.post("/api/replay", json={"dropped": s["cruft"]}).json()
    assert r["result"]["changed"] == 0 and r["steps_after"] < r["steps_before"]
    assert client.get("/api/decide?min_use=5").status_code == 422
