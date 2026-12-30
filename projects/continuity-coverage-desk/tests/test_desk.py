from fastapi.testclient import TestClient

from contdesk import core
from contdesk.api import app

client = TestClient(app)


def ask(planned=(), out=()):
    return client.post("/api/assess", json={"planned": list(planned), "out": list(out)}).json()


def test_a_named_but_untrained_backup_does_not_count_as_cover():
    assert "Intune device management" in ask(out=["ben"])["stranded"]
    assert "Microsoft 365 mail and files" not in ask(out=["ben"])["stranded"]
    assert "intune:cover" in {g["id"] for g in ask()["gaps"]}


def test_an_absence_strands_only_what_nobody_else_can_run():
    assert ask()["stranded"] == []
    assert ask(out=["dev"])["stranded"] == ["Office network, two sites"]
    assert "Phones and help line" in ask(out=["dev", "cleo"])["stranded"]


def test_planning_a_gap_does_not_remove_the_risk():
    before, after = ask(), ask(planned=["idp:cover"])
    assert len(after["gaps"]) == len(before["gaps"])
    assert after["open"] == before["open"] - 1 and after["urgent"] == before["urgent"] - 1
    assert ask(planned=["idp:cover"], out=["ana"])["stranded"] == ["Okta sign-in"]


def test_overdue_work_and_missing_agreements_are_found():
    found = {g["id"]: g for g in core.gaps()}
    assert {"cases:test", "cloudcase:baa", "pt-1", "rev-priv", "dialtone:renewal"} <= set(found)
    assert not {"phones:test", "msp:baa", "rev-users:baa", "rev-users"} & set(found)


def test_the_report_separates_planned_from_unplanned():
    text = client.post("/api/report", json={"planned": ["cloudcase:baa"]}).text
    planned, unplanned = text.split("Urgent with no plan:")
    assert "Send the BAA for signature" in planned
    assert "No signed BAA: Case records host" not in unplanned
    assert "nothing yet" in client.post("/api/report", json={}).text


def test_an_unknown_person_or_gap_names_the_field():
    for field, body in (("out", {"out": ["zed"]}), ("planned", {"planned": ["x"]})):
        res = client.post("/api/assess", json=body)
        assert res.status_code == 422 and res.json()["detail"][0]["loc"][-1] == field


def test_cross_training_is_spread_over_the_team():
    fixes = [g["fix"] for g in core.gaps() if g["id"].endswith(":cover")]
    assert max(fixes.count(f) for f in fixes) <= 2
