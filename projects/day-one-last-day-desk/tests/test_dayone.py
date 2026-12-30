from fastapi.testclient import TestClient

from dayone import core
from dayone.api import app

client = TestClient(app)


def ask(applied=(), days_ahead=0):
    return client.post("/api/assess", json={"applied": list(applied), "days_ahead": days_ahead}).json()


def ids(result):
    return {f["id"] for f in result["findings"]}


def test_a_leaver_is_flagged_only_once_the_last_day_has_come():
    assert not any(i.startswith("kwong:") for i in ids(ask()))
    assert {"kwong:enabled", "kwong:sessions", "kwong:device"} <= ids(ask(days_ahead=4))
    assert "jcole:enabled" in ids(ask())


def test_a_fix_closes_its_own_gap_and_no_other():
    before = ids(ask())
    for finding in before:
        after = ids(ask([finding]))
        assert finding not in after, finding
        assert after - before <= {finding.split(":")[0] + ":mfa"}, finding
        assert before - after == {finding}, finding


def test_fixing_everything_leaves_nothing_open():
    applied, result = [], ask()
    while result["findings"]:
        applied += ids(result)
        result = ask(applied)
    assert result["counts"] == {"breach": 0, "risk": 0, "cost": 0}


def test_a_late_laptop_order_is_flagged_with_the_country_lead_time():
    found = {f["id"]: f for f in ask()["findings"]}
    assert "Japan" in found["asato:laptop"]["evidence"]
    assert "cpeeters:laptop" not in found
    assert "oevans:account" not in found


def test_evidence_lists_open_and_closed_gaps():
    text = client.post("/api/evidence", json={"applied": ["psingh:enabled"]}).text
    assert "closed in dry run,breach,Priya Singh" in text
    assert "open,breach,Priya Singh" in text
    assert len(text.splitlines()) == 1 + len(core.assess()["findings"])
