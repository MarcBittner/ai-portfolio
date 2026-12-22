import pytest
from fastapi.testclient import TestClient

from signoff.api import app, desk
from signoff.engine import BUILDER, Desk, Refused
from signoff.roadmap import BUILDS, plan

SAM = "Sam (second reviewer)"


def failing(d: Desk, brand: str) -> list[dict]:
    return [f for f in d.figures(brand) if not f["ok"]]


def test_each_seeded_fault_is_found_and_named():
    d = Desk()
    assert [f["cause"].split(":")[0] for f in failing(d, "Northfield Snacks")] == ["Wrong definition"]
    assert [f["cause"].split(":")[0] for f in failing(d, "Harbor Pet Co")] == ["Counted twice"]
    assert [f["cause"].split(":")[0] for f in failing(d, "Brightleaf Home")] == ["Feed is late"]
    assert failing(d, "Cedar Peak Drinks") == []


def test_certified_datasets_fix_queries_but_not_a_missing_feed():
    d = Desk()
    for brand in ("Northfield Snacks", "Harbor Pet Co", "Brightleaf Home"):
        d.use_certified(brand)
    assert failing(d, "Northfield Snacks") == [] and failing(d, "Harbor Pet Co") == []
    assert failing(d, "Brightleaf Home")
    assert d.reload_feed("Brightleaf Home") == 2
    assert d.reload_feed("Brightleaf Home") == 0
    assert failing(d, "Brightleaf Home") == []


def test_release_gate():
    d = Desk()
    with pytest.raises(Refused):
        d.publish("Cedar Peak Drinks")
    assert d.run_checks("Harbor Pet Co")["status"] == "blocked"
    with pytest.raises(Refused):
        d.sign_off("Harbor Pet Co", SAM)
    d.run_checks("Cedar Peak Drinks")
    with pytest.raises(Refused, match="built"):
        d.sign_off("Cedar Peak Drinks", BUILDER)
    d.sign_off("Cedar Peak Drinks", SAM)
    d.publish("Cedar Peak Drinks")
    assert d.client_view()[0]["signed_by"] == SAM
    d.use_certified("Cedar Peak Drinks")
    assert d.client_view() == []


def test_wrong_number_in_the_summary_blocks_sign_off():
    d = Desk()
    brand = "Cedar Peak Drinks"
    good = d.template_summary(brand)
    assert all(n["ok"] for n in d.check_text(brand, good))
    d.run_checks(brand)
    d.save_commentary(brand, good + " Sales rose 40% to $9.9m.")
    with pytest.raises(Refused, match="40%"):
        d.sign_off(brand, SAM)


def test_roadmap_respects_dependencies_and_capacity():
    for goal in ("balanced", "retain", "win", "hours"):
        steps = plan(13, 65, 4000, goal)["steps"]
        seen: set[str] = set()
        for s in steps:
            assert set(s["needs"]) <= seen
            seen.add(s["name"])
        assert len(steps) == len(BUILDS)
        assert sum(s["weeks"] for s in steps if s["this_quarter"]) <= 13


def test_api_walk():
    desk.reset()
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert c.get("/").status_code == 200
    base = "/api/reports/Northfield Snacks"
    assert c.post(f"{base}/check").json()["status"] == "blocked"
    c.post(f"{base}/certified")
    assert c.post(f"{base}/check").json()["status"] == "staged"
    assert c.post(f"{base}/draft").json()["source"] == "written template"
    assert c.post(f"{base}/signoff", json={"reviewer": SAM}).status_code == 200
    assert c.post(f"{base}/publish").status_code == 200
    assert c.get("/api/client").json()[0]["brand"] == "Northfield Snacks"
    assert c.get("/api/reports/nobody").status_code == 404
