from fastapi.testclient import TestClient

from runreview import analysis, data, note, trace
from runreview.api import app

client = TestClient(app)


def kinds(run_id):
    return sorted((f["channel"], f["kind"]) for f in analysis.findings(run_id))


def test_each_planted_fault_is_found_and_clean_runs_are_quiet():
    assert kinds("R-101") == []
    assert kinds("R-104") == []
    assert kinds("R-102") == [("speed_rpm", "limit"), ("vibration", "subsynchronous")]
    assert kinds("R-103") == [("tip_bar", "dropout"), ("tit_c", "drift"), ("tit_c", "limit")]


def test_confirming_a_high_finding_holds_the_unit():
    ids = [f["id"] for f in analysis.findings("R-102")]
    assert analysis.verdict("R-102", {})["state"] == "open"
    one = analysis.verdict("R-102", {ids[-1]: {"call": "confirm", "reason": ""}})
    assert (one["state"], one["unit"]) == ("hold", "TA-002")
    calls = {i: {"call": "dismiss", "reason": "sensor fault"} for i in ids}
    assert analysis.verdict("R-102", calls)["state"] == "cleared"


def test_dismissing_without_a_reason_names_the_field():
    fid = analysis.findings("R-102")[0]["id"]
    r = client.post("/api/verdict", json={"run": "R-102", "decisions": {fid: {"call": "dismiss", "reason": " "}}})
    assert r.status_code == 422 and r.json()["error"]["field"] == "reason"
    assert client.post("/api/verdict", json={"run": "R-9", "decisions": {}}).json()["error"]["field"] == "run"


def test_unit_tree_lot_and_design_revision():
    u = trace.unit("TA-002")
    assert [p["depth"] for p in u["parts"]][0] == 0 and len(u["parts"]) == 6
    assert trace.units_with_lot("BL-7") == ["TA-002", "TA-004"]
    assert u["stale"] == []
    assert trace.unit("TA-004")["stale"] == ["BR-41"]
    assert trace.unit("TA-002", new_release=True)["stale"] == ["BR-21"]
    assert trace.unit("BR-21") is None


def test_note_check_passes_the_computed_note_and_catches_the_planted_errors():
    for run_id in data.RUNS:
        assert note.check(run_id, note.write(run_id))["passed"], run_id
    r = note.check("R-102", note.sample_draft())
    assert not r["passed"] and "BR-31" in r["wrong"] and len(r["wrong"]) == 2


def test_page_and_run_data():
    assert "Test stand" in client.get("/").text
    body = client.get("/api/runs/R-103").json()
    assert None in body["series"]["tip_bar"]["max"]
    assert client.get("/api/units/TA-009").status_code == 404
