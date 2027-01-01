import httpx
import pytest

from truckentry.agent import Agent

ENTRY = {"policy": "CT-1", "value": 100}


def rows(url, run, key="k"):
    return httpx.get(f"{url}/runs/{run}/entries", params={"request_key": key}).json()


def test_the_client_system_takes_one_entry_twice_as_two(client_system):
    for _ in range(2):
        httpx.post(f"{client_system}/runs/a/entries", json={"request_key": "k", "fields": ENTRY})
    assert len(rows(client_system, "a")) == 2


def test_a_late_answer_has_saved_and_the_agent_reads_back_instead_of_sending_again(client_system):
    agent = Agent(client_system, "b")
    outcomes = [agent.enter(f"k{i}", ENTRY) for i in range(12)]
    assert "saved, answer came too late" in outcomes
    assert all(len(rows(client_system, "b", f"k{i}")) == 1 for i in range(12))


def test_sent_twice_makes_one_entry(client_system):
    agent = Agent(client_system, "c")
    assert agent.enter("k", ENTRY) == "entered"
    assert agent.enter("k", ENTRY) == "already there"
    assert len(rows(client_system, "c")) == 1


def test_a_corrected_request_changes_the_entry_and_keeps_both_versions(client_system):
    agent = Agent(client_system, "d")
    agent.enter("k", ENTRY)
    assert agent.enter("k", ENTRY | {"value": 200}) == "changed"
    [row] = rows(client_system, "d")
    assert row["fields"]["value"] == 200 and [v["value"] for v in row["versions"]] == [100, 200]


def test_visitors_do_not_share_entries_and_a_run_can_be_dropped(client_system):
    Agent(client_system, "e").enter("k", ENTRY)
    assert rows(client_system, "f") == []
    httpx.delete(f"{client_system}/runs/e")
    assert rows(client_system, "e") == []


def test_no_answer_at_all_is_an_error():
    with pytest.raises(httpx.HTTPError):
        Agent("http://127.0.0.1:1", "g").enter("k", ENTRY)
