from fastapi.testclient import TestClient

from golive import core
from golive.api import app

client = TestClient(app)


def count(a, key):
    return next(c["count"] for c in a["checks"] if c["id"] == key)


def test_every_planted_fault_is_found():
    for key, p in core.PRACTICES.items():
        a = core.assess(key)
        for check, n in p["faults"].items():
            assert count(a, check) == n, (key, check)


def test_the_fixes_and_gates_make_a_practice_ready():
    a = core.assess("juniper", set(core.CHECKS), set(core.CONTROLS))
    assert a["status"] == "Ready" and not a["blockers"]
    assert all(c["count"] == 0 for c in a["checks"])


def test_a_clean_feed_alone_does_not_pass_the_security_gates():
    a = core.assess("juniper", set(core.CHECKS))
    assert a["status"] != "Ready"
    assert any("agreement" in b for b in a["blockers"])


def test_a_target_before_the_open_controls_can_finish_is_at_risk():
    late = core.assess("juniper", golive=core.TODAY)
    assert late["status"] == "At risk" and late["earliest"] > late["golive"]


def test_the_warehouse_never_takes_a_bad_row_and_the_money_adds_up():
    sent = core.build("bayfield").execute("SELECT SUM(amount) FROM charge").fetchone()[0]
    for fixes in (set(), {"dup"}, set(core.CHECKS)):
        w = core.assess("bayfield", fixes)["warehouse"]
        assert w["loaded"] + w["held"] == sent
        rows = core.csv_export("bayfield", fixes).strip().split("\n")[1:]
        assert len(rows) == w["rows"]
        assert not any("LOCUM" in r and "provider" not in fixes for r in rows)
        assert not any(r.split(",")[4].endswith("X") for r in rows)


def test_the_api_carries_the_visitors_choices_and_names_a_wrong_field():
    out = client.post("/api/plan", json={"practices": {"cedar": {"fixes": list(core.CHECKS), "done": ["downtime"]}}}).json()
    cedar = next(p for p in out["practices"] if p["id"] == "cedar")
    assert cedar["status"] == "Ready" and "Nothing open" in cedar["report"]
    bad = client.post("/api/plan", json={"practices": {"cedar": {"fixes": ["nope"]}}})
    assert bad.status_code == 422 and bad.json()["detail"][0]["loc"] == ["body", "fixes"]
    assert client.get("/api/warehouse/nope.csv").status_code == 404
    assert client.get("/static/app.js").status_code == 200
