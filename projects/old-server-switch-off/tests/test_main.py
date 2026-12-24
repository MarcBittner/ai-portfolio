import pytest
from fastapi.testclient import TestClient

from switchoff.main import AFTER, SAMPLE, create_app


@pytest.fixture
def client(tmp_path):
    (tmp_path / "index.html").write_text("page")
    return TestClient(create_app(tmp_path))


def test_the_sample_is_answered(client):
    sample = client.get("/api/sample").json()
    got = client.post("/api/check", json=sample["case"]).json()
    assert (got["answer"], got["earliest"]) == ("no", "2027-01-19")
    assert client.post("/api/check", json=sample["case"] | sample["after"]).json()["answer"] == "no"


def test_the_plan_is_a_private_download_without_an_extension_in_its_path(client):
    r = client.post("/api/plan", json=SAMPLE)
    assert r.headers["cache-control"] == "private, no-store"
    assert 'filename="switch-off-dc01.md"' in r.headers["content-disposition"]
    assert r.text.startswith("# Switch off DC01")


def test_two_visitors_do_not_see_each_other(client):
    before = client.post("/api/check", json=SAMPLE).json()
    client.post("/api/check", json=SAMPLE | AFTER | {"old": {"name": "OTHER", "ip": "10.9.9.9"}})
    assert client.post("/api/check", json=SAMPLE).json() == before


@pytest.mark.parametrize("change, words", [
    ({"old": {"name": "DC01", "ip": "10.20.0"}}, "not an IPv4 address"),
    ({"old": {"name": "DC 01'", "ip": "10.20.0.10"}}, "The old server's name can hold"),
    ({"new": {"name": "dc01", "ip": "10.20.0.12"}}, "same name"),
    ({"new": {"name": "DC03", "ip": "10.20.0.10"}}, "takes it over"),
    ({"off": "2027-01-10"}, "before the first day"),
    ({"off": "9999-12-31"}, "The switch-off day has to be a date from 2000 to 2100"),
    ({"off": "x"}, "The switch-off day has to be a date"),
    ({"files": {"gpo": "x" * 3_000_001}}, "Group Policy report is over 3 MB"),
    ({"domain": "corp example"}, "not a domain name"),
    ({"later": {"dhcp": "x"}}, "on which day"),
    ({"files": {"other": "x"}}, "files"),
])
def test_a_wrong_entry_is_refused_in_words(client, change, words):
    r = client.post("/api/check", json=SAMPLE | change)
    assert r.status_code == 422 and words in r.json()["error"]


def test_too_much_is_refused(client):
    assert client.post("/api/check", content=b"x" * 8_000_001).status_code == 413


def test_more_uses_than_anyone_can_work_through_are_refused_fast(client):
    rows = "\n".join(f"h{i} CNAME h{i - 1}" for i in range(1, 60_000)) + "\nh0 CNAME dc01"
    r = client.post("/api/check", json=SAMPLE | {"files": SAMPLE["files"] | {"zone": rows}})
    assert r.status_code == 422 and "2,000" in r.json()["error"]


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_a_wrong_address_leads_back_to_the_page(client):
    r = client.get("/nope", follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (303, "/")
    assert client.get("/api/nope").json() == {"error": "There is nothing at this address."}


def test_a_request_that_is_not_json_is_refused_in_words(client):
    r = client.post("/api/check", content=b"{", headers={"content-type": "application/json"})
    assert r.json() == {"error": "This is not a request this service can read."}
