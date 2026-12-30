from fastapi.testclient import TestClient

from promoswap import core
from promoswap.api import app

client = TestClient(app)


def kinds(plan):
    return sorted(f["kind"] for f in core.check(plan))


def test_default_plan_shows_each_fault_with_its_window():
    found = core.check(core.default_plan())
    assert sorted(f["kind"] for f in found) == ["noend", "overlap", "plan", "promise", "promise"]
    late = next(f for f in found if f["id"] == "promise:sale-banner:none")
    assert (late["from"], late["until"]) == ("2027-01-08T09:00", "2027-01-08T10:00")


def test_fixing_one_at_a_time_ends_clean():
    plan = core.default_plan()
    for _ in range(12):
        found = core.check(plan)
        if not found:
            break
        plan = client.post("/api/fix", json={"plan": plan, "finding_id": found[0]["id"]}).json()
    assert core.check(plan) == []
    assert core.release(plan)["notes"].startswith("Release notes, ready")


def test_preview_loses_subscribe_until_the_plan_is_attached():
    plan = core.default_plan()
    assert core.preview(plan, "2027-01-11T12:00")["subscribe"] is False
    assert kinds(core.fix(plan, "plan:melts-duo")).count("plan") == 0
    assert core.preview(core.fix(plan, "plan:melts-duo"), "2027-01-11T12:00")["subscribe"] is True


def test_bad_input_names_the_field():
    plan = core.default_plan()
    plan["swaps"][0]["end"] = "2027-01-01T00:00"
    r = client.post("/api/check", json=plan)
    assert r.status_code == 422 and "end:" in r.text
