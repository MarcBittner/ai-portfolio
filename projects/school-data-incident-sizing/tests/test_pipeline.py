import pytest
from fastapi.testclient import TestClient

from schooldata import pipeline
from schooldata.app import app

FAULTS = [k for k, v in pipeline.INCIDENTS.items() if v["check"]]


def values(result, field):
    return {m["key"]: m[field] for m in result["metrics"]}


def test_clean_load_publishes_with_no_alert():
    result = pipeline.run("none")
    assert result["published_ok"] and result["alert"] is None
    assert all(c["passed"] for c in result["checks"])


@pytest.mark.parametrize("incident", FAULTS)
def test_only_the_matching_check_fails_and_publish_is_held(incident):
    result = pipeline.run(incident)
    assert [c["key"] for c in result["checks"] if not c["passed"]] == [pipeline.INCIDENTS[incident]["check"]]
    assert not result["published_ok"]
    assert values(result, "published") != values(result, "unchecked")
    assert result["alert"]["rows"] > 0 and result["alert"]["severity"] == "SEV-1"


@pytest.mark.parametrize("incident", FAULTS)
def test_fix_returns_exactly_the_clean_numbers(incident):
    result = pipeline.run(incident, True)
    assert result["published_ok"] and result["alert"]["resolved"]
    assert values(result, "published") == values(pipeline.run("none"), "published")


def test_sizing_matches_what_was_injected():
    missing = pipeline.run("missing_file")["alert"]
    assert (missing["rows"], missing["students"], missing["school_count"], missing["days"]) == (900, 300, 2, 3)
    resend = pipeline.run("resend")["alert"]
    assert (resend["students"], resend["school_count"], resend["days"]) == (450, 3, 10)
    assert pipeline.run("new_code")["alert"]["wrongly_on_call_list"] > 0


def test_api():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert "attendance" in client.get("/").text
    assert client.get("/api/load?incident=resend").json()["alert"]["first_date"]
    assert client.get("/api/load?incident=nope").status_code == 404
