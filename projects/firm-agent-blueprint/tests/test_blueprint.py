import pytest
from fastapi.testclient import TestClient

from blueprint import adoption, agent, analysis, files
from blueprint.api import app

client = TestClient(app)


def status(result):
    return {p["provider"]: p["status"] for p in result["providers"]}


def test_map_finds_who_really_does_records():
    records = next(s for s in analysis.workflow_map("mva")["steps"] if s["key"] == "records")
    assert records["manual"] == "Paralegal" and records["actual"] == "Case manager" and records["mismatch"]


def test_plan_ranks_and_moves_only_chosen():
    none = analysis.plan([])
    assert none["after"]["cycle_days"] == none["before"]["cycle_days"] and none["hours_saved"] == pytest.approx(0)
    one = analysis.plan(["records"])
    assert one["after"]["cases_per_attorney"] > one["before"]["cases_per_attorney"]
    assert one["after"]["cycle_days"] < one["before"]["cycle_days"]
    assert one["after"]["revenue_per_matter"] == one["before"]["revenue_per_matter"]
    ranks = [a["hours_per_week_built"] for a in one["agents"]]
    assert ranks == sorted(ranks, reverse=True)


@pytest.mark.parametrize("share", [-.1, .95, float("nan")])
def test_plan_rejects_bad_share(share):
    with pytest.raises(ValueError):
        analysis.plan(["records"], {"records": share})


def test_agent_on_sample_file():
    r = agent.run(files.SAMPLES["rivera"], ask=lambda note, visitor: ([], "stub"))
    s = status(r)
    assert s["Cedar Spine Clinic"] == "overdue"
    assert s["Harbor Point Imaging"] == "not requested"
    assert s["Lakeside Orthopedics"] == "not treated"
    assert s["Union Street Pharmacy"] == "complete"
    assert not r["ready"] and len(r["drafts"]) == 2


def test_complete_file_is_ready():
    r = agent.run(files.SAMPLES["lindqvist"], ask=lambda note, visitor: ([], "stub"))
    assert r["ready"] and r["drafts"] == []


def test_model_names_must_be_in_the_note():
    r = agent.run(files.SAMPLES["lindqvist"], ask=lambda n, v: (["Phantom Valley Clinic", "Dr. Lee"], "stub"))
    assert r["rejected_from_model"] == ["Dr. Lee", "Phantom Valley Clinic"]
    assert "Phantom Valley Clinic" not in status(r)


def test_model_failure_falls_back():
    def broken(note, visitor):
        raise OSError

    assert "model unavailable" in agent.run(files.SAMPLES["rivera"], ask=broken)["source"]


def test_closed_files_report_misses():
    p = agent.check_closed_files()
    assert p["caught"] + p["missed"] == p["gaps"]
    assert p["caught"] > 0 and p["missed"] > 0 and p["dollars_caught"] < p["dollars_left_out"]


def test_adoption_flags_stalls():
    people = {p["name"]: p["status"] for p in adoption.report()["people"]}
    assert people["Paralegal B"] == "Stalled"
    assert people["Senior partner"] == "Never started"
    assert people["Case manager A"] == "Using"


def test_api():
    assert client.get("/health").status_code == 200
    assert client.get("/api/map/nope").status_code == 404
    assert client.post("/api/run", json={"matter": "rivera", "note": "x" * 3000}).status_code == 422
    assert "which agent" in client.get("/").text
