import json

import hcl2
import pytest
from fastapi.testclient import TestClient

from oncallplan import note
from oncallplan.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def ask():
    return client.get("/api/sample").json()


def run(body):
    response = client.post("/api/analyse", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def recommended(result):
    return {r["key"]: r["recommended"] for r in result["rules"] if r["recommended"]}


def test_sample_opens_on_the_problem(ask):
    r = run(ask)
    assert r["load"]["fedramp"]["after"] == 7.0 and r["totals"]["pages"] == 149
    assert r["rota"]["unfilled"] == [{"week": "2027-01-18", "slot": "fedramp_secondary"}]


def test_muting_the_noisiest_loses_real_pages_and_an_incident(ask):
    first = run(ask)
    r = run({**ask, "changes": {key: {"mute": True} for key in first["noisiest"]}})
    assert r["totals"]["proposed_lost"] == 14
    assert r["totals"]["proposed_incidents_lost"] == ["INC-2226"]
    assert r["totals"]["can_ship_pages"] == 149 and r["terraform"] == ""


def test_safe_changes_wait_for_the_security_sign_off_then_ship_as_terraform(ask):
    changes = recommended(run(ask))
    unsigned = run({**ask, "changes": changes})
    assert unsigned["totals"]["proposed_lost"] == 0 and unsigned["totals"]["can_ship_pages"] == 48
    signed = run({**ask, "changes": changes, "signer": "Security partner"})
    assert signed["totals"]["can_ship_pages"] == 39 and signed["load"]["fedramp"]["after"] == 1.5
    routing = hcl2.loads(signed["terraform"])["locals"][0]["alarm_routing"]
    assert len(routing) == len(changes) and "rds-cpu-high" not in signed["terraform"]
    assert "gov-threat-finding" not in unsigned["terraform"]


def test_clearing_one_more_engineer_closes_the_gap(ask):
    r = run({**ask, "clear_name": "Engineer D", "clear_from": "2027-01-18"})
    assert r["rota"]["unfilled"] == []
    week = next(w for w in r["rota"]["weeks"] if w["week"] == "2027-01-18")
    assert {week["slots"]["fedramp_primary"], week["slots"]["fedramp_secondary"]} == {"Engineer A", "Engineer D"}
    late = run({**ask, "clear_name": "Engineer D", "clear_from": "2027-01-25"})
    assert late["rota"]["unfilled"]


def test_readers_own_log_is_checked_line_by_line(ask):
    bad = ask["pages_csv"].splitlines()
    bad[2] = bad[2].replace("sev2", "urgent").replace("sev3", "urgent").replace("sev1", "urgent")
    response = client.post("/api/analyse", json={**ask, "pages_csv": "\n".join(bad)})
    assert response.status_code == 422 and response.json()["errors"][0].startswith("page log line 3: severity")
    for broken in ("", "nonsense", "a,b\n1,2", ask["pages_csv"].replace("Engineer A", "Nobody")):
        assert client.post("/api/analyse", json={**ask, "pages_csv": broken}).status_code == 422
    assert client.post("/api/analyse", json={**ask, "roster_csv": "name\nx"}).status_code == 422
    assert client.post("/api/analyse", content=b"x" * 1_100_000).status_code == 413


def test_the_next_good_request_works_after_a_bad_one(ask):
    client.post("/api/analyse", json={**ask, "pages_csv": "nonsense"})
    assert run(ask)["totals"]["pages"] == 149


def test_note_without_a_model_says_it_is_rule_based(ask):
    body = client.post("/api/note", json=ask).json()
    assert body["source"] == "rules" and "No model" in body["why"] and "2027-01-18" in body["text"]


def test_note_when_the_model_is_down(ask, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    body = client.post("/api/note", json=ask).json()
    assert body["source"] == "rules" and body["why"] == "The model did not answer."


@pytest.mark.parametrize("draft, reason", [
    ("Week of 2027-01-18 is open. We had 999 pages.", "number"),
    ("Week of 2027-01-18 is open. Mute gov-made-up-alert.", "alert"),
    ("Week of 2027-01-18 is open. Engineer Z takes it.", "person"),
    ("Week of 2027-01-18 aside, every slot is covered.", "covered"),
    ("All is calm this week.", "left out"),
    ("", "empty"),
])
def test_code_refuses_what_the_facts_do_not_say(ask, draft, reason):
    assert reason in note.refused(draft, run(ask))


def test_a_faithful_draft_is_shown_as_the_models(ask):
    draft = "FedRAMP on-call is woken 7 nights a week, limit 2. The week of 2027-01-18 is not covered."
    out = note.write(run(ask), chat=lambda *a: (draft, "some-model"))
    assert out == {"text": draft, "source": "model", "label": "some-model", "why": ""}


def test_monday_list_names_the_pending_sign_off_and_then_the_changes_to_ship(ask):
    changes = recommended(run(ask))
    titles = [d["title"] for d in run({**ask, "changes": changes})["decisions"]]
    assert "Security sign-off needed for gov-threat-finding" in titles and "Ship 6 alert change(s)" in titles
    titles = [d["title"] for d in run({**ask, "changes": changes, "signer": "Security partner"})["decisions"]]
    assert "Ship 7 alert change(s)" in titles and not any(t.startswith("Security sign-off") for t in titles)


@pytest.mark.parametrize("field, raw", [("limit", "NaN"), ("weeks", "1e400"), ("pages_csv", '"\\ud800"')])
def test_values_json_cannot_echo_are_refused_not_crashed(ask, field, raw):
    body = json.dumps({**ask, field: "@"}).replace('"@"', raw)
    response = client.post("/api/analyse", content=body, headers={"content-type": "application/json"})
    assert response.status_code == 422 and response.json()["errors"]
