import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from windowdesk.main import app

client = TestClient(app)


@pytest.fixture
def night():
    return client.get("/api/sample").json()


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "<title>" in client.get("/").text


def test_sample_waits_for_two_decisions(night):
    r = client.post("/api/night", json=night)
    assert r.headers["cache-control"] == "private, no-store"
    d = r.json()
    assert d["status"] == "ready" and [c["level"] for c in d["checks"]].count("block") == 2


def test_blocked_start_is_a_409(night):
    night["actions"] = [{"do": "run"}]
    r = client.post("/api/night", json=night)
    assert r.status_code == 409 and "2 checks" in r.json()["detail"]


@pytest.mark.parametrize(("part", "key", "value"), [
    ("ticket", "start", "25:00"), ("ticket", "end", "late"), ("ticket", "database", ""), ("times", "restore", 0),
    ("times", "DBA", "soon"), (None, "trouble", "fire"), (None, "actions", [{"do": "fly"}]), (None, "extra", 1),
    (None, "script", "x" * 60_001), (None, "script", "SELECT '\0';"),
])
def test_wrong_input_is_a_422_in_words(night, part, key, value):
    (night[part] if part else night)[key] = value
    r = client.post("/api/night", json=night)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


@pytest.mark.parametrize("junk", ["", "{", "[]", "null", "{}", '{"ProjectVariables": 3}',
                                  '{"ProjectVariables": {"p": {"Templates": [], "Variables": {}}}}',
                                  "[" * 50_000, "<a>" * 20_000, "['" * 30_000, "/*" * 30_000])
def test_junk_papers_are_findings_not_errors(night, junk):
    for part in ("variables", "report", "script", "runonce"):
        r = client.post("/api/night", json={**night, part: junk})
        assert r.status_code == 200, part


def test_log_reader_removes_credentials():
    r = client.post("/api/log", json={"text": "Login failed for user 'svc'. Password=abc123;"}).json()
    assert r["team"] == "DBA" and r["removed"] == 1 and "abc123" not in str(r)
    assert client.post("/api/log", json={"text": " "}).status_code == 422
    assert client.post("/api/log", content=b"x" * 900_000).status_code == 413


def test_nights_at_the_same_time_do_not_touch_each_other(night):
    night["variables"] = night["variables"].replace('"sql-prod-11",\n          "t-db": "Tidewell_UAT"',
                                                    '"sql-prod-11",\n          "t-db": "Tidewell_Prod"')
    night["signoffs"] = ["[dbo].[Loan].[BrokerNote]"]
    runs = [{**night, "actions": [{"do": "run"}, {"do": "restore"}]}, {**night, "trouble": "none", "actions": [{"do": "run"}]}]
    with ThreadPoolExecutor(8) as ex:
        out = list(ex.map(lambda i: client.post("/api/night", json=runs[i % 2]).json()["result"], range(16)))
    assert out == ["rolled back", "deployed"] * 8


@pytest.mark.parametrize("text", ["a" * 199_000, "password=" + " " * 190_000 + "x", "x://a:" * 33_000, "a\n" * 99_000,
                                  "transaction log for database " * 6_800])
def test_a_very_long_log_is_read_quickly(text):
    began = time.monotonic()
    assert client.post("/api/log", json={"text": text}).status_code == 200
    assert time.monotonic() - began < 4


def test_unknown_address_leads_back_to_the_page():
    r = client.get("/old/link")
    assert r.status_code == 404 and 'href="/"' in r.text


def test_too_many_decisions_is_said_in_words(night):
    night["actions"] = [{"do": "run"}] * 41
    assert "Start the night again" in client.post("/api/night", json=night).json()["detail"]
