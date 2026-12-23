from fastapi.testclient import TestClient

from tracedesk import rules
from tracedesk.api import app

client = TestClient(app)


def fix(key):
    return {"type": "fix", "key": key, "cause": "cause", "action": "action"}


def keys(result):
    return {f["key"] for f in result["findings"]}


def close_all(release):
    actions = []
    while (found := rules.evaluate(release, actions))["findings"]:
        actions.append(fix(found["findings"][0]["key"]))
        assert len(actions) < 40
    return actions


def test_planted_gaps_are_found_and_nothing_else():
    assert keys(rules.evaluate("braking-4.2")) == {
        "suspect:SWR-20", "gap:SYS-50", "stale:TC-10", "review:UNIT-10", "review:DES-40", "fail:TC-30", "anomaly:ANM-7",
    }
    assert keys(rules.evaluate("lane-keeping-2.7.1")) == set()


def test_trace_is_bidirectional():
    items = {i["id"]: i for i in rules.evaluate("braking-4.2")["items"]}
    assert set(items["SWR-30"]["up"]) == {"SYS-30", "PRD-30"}
    assert set(items["SWR-30"]["down"]) == {"DES-30", "UNIT-30", "TC-30", "ANM-7"}
    assert "PRD-30" in items["ANM-7"]["up"]


def test_updating_a_requirement_makes_its_own_links_suspect():
    after = keys(rules.evaluate("braking-4.2", [fix("suspect:SWR-20")]))
    assert {"suspect:DES-20", "suspect:TC-20"} <= after
    assert "suspect:SWR-20" not in after


def test_raised_change_lists_impact_and_blocks_release():
    result = rules.evaluate("lane-keeping-2.7.1", [{"type": "change", "key": "SYS-60", "cause": "new limit"}])
    assert set(result["changes"][0]["impacted"]) == {"SWR-60", "DES-60", "UNIT-60", "TC-60"}
    assert keys(result) == {"suspect:SWR-60"}
    assert result["baseline"] is None


def test_closing_every_finding_gives_a_baseline():
    result = rules.evaluate("braking-4.2", close_all("braking-4.2"))
    assert result["verdict"] == "Ready to baseline"
    assert result["baseline"]["id"].startswith("BL-4.2.0-rc3-")
    assert all(c["verified"] for c in result["closed"])
    assert all(m["percent"] == 100 for m in result["measures"].values())


def test_api_needs_cause_and_action():
    empty = {"release": "braking-4.2", "actions": [{"type": "fix", "key": "stale:TC-10"}]}
    assert client.post("/api/review", json=empty).status_code == 422
    assert client.post("/api/review", json={"release": "nope"}).status_code == 404


def test_packet_and_page():
    text = client.post("/api/packet", json={"release": "braking-4.2", "actions": [fix("stale:TC-10")]}).text
    assert "Root cause: cause" in text and "ANM-7" in text
    assert client.get("/health").json() == {"status": "ok"}
    assert "Driving release trace desk" in client.get("/").text
