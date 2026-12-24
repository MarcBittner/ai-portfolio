import copy
import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from sprintdesk import make_sample, service
from sprintdesk.main import app

client = TestClient(app)
SAMPLE = service.sample()


def ask(change=lambda s: None, files=None, status=200):
    sprint = copy.deepcopy(SAMPLE["sprint"])
    change(sprint)
    r = client.post("/api/plan", json={"sprint": sprint, "files": files})
    assert r.status_code == status, r.text
    return r.json()


def by_id(answer):
    return {w["id"]: w for w in answer["work"]}


def pin(id, call):
    return lambda s: next(w for w in s["work"] if w["id"] == id).update(pin=call)


def test_sample_files_are_the_generated_ones():
    assert make_sample.files() == {n: t for n, t in SAMPLE["files"].items()}


def test_the_table_the_log_blames_most_is_not_where_trouble_starts():
    causes = {c["task"]: c for c in ask()["causes"]}
    assert "mart_partner_leads" not in causes
    assert causes["int_sessions"]["total_hours"] == 97 and causes["sync_crm"]["total_hours"] == 30
    # The noisiest alert heals itself on 23 nights and costs almost nothing.
    assert causes["sync_ad_spend"]["healed"] == 23 and causes["sync_ad_spend"]["hours"] < 2


def test_fixing_first_keeps_more_promises_than_fixing_nothing():
    a = ask()
    assert (a["summary"]["kept"], a["summary"]["nothing_fixed"]["kept"], a["summary"]["promised"]) == (5, 4, 7)
    assert a["summary"]["complete"]
    left_out = ask(pin("F1", "out"))
    assert left_out["summary"]["kept"] == 4 and left_out["summary"]["cost"] > a["summary"]["cost"]
    assert left_out["summary"]["cost"] - a["summary"]["cost"] == by_id(a)["F1"]["without"]["extra"]


def test_nobody_works_more_hours_than_they_have():
    for p in ask()["people"]:
        for d in p["days"]:
            assert d["repair"] + sum(d["work"].values()) <= d["build"] + 0.02


def test_message_gives_a_date_and_names_no_engineer():
    text = by_id(ask())["P4"]["message"]
    assert "Friday 16 October" in text and "The new date is" in text
    assert not any(p["name"] in text for p in SAMPLE["sprint"]["team"] if p["name"] != "You")


def test_a_message_promises_no_date_when_there_is_none():
    def nobody_streams(s):
        for p in s["team"]:
            p["skills"] = [k for k in p["skills"] if k != "streaming"]
    w = by_id(ask(nobody_streams))["P3"]
    assert w["next_date"] is None and "I do not have a date" in w["message"] and w["reason"]["kind"] == "skill"


def test_a_visitors_files_change_the_answer():
    files = dict(SAMPLE["files"])
    head, *rows = files["oncall_log.csv"].splitlines()
    files["oncall_log.csv"] = "\n".join([head] + [r for r in rows if ",Imani," not in r])
    a = ask(files=files)
    assert a["summary"]["repair_hours"] < 25 < ask()["summary"]["repair_hours"]


def test_two_visitors_do_not_see_each_other():
    alone = [ask(pin("F1", c)) for c in ("auto", "out")]
    with ThreadPoolExecutor(4) as pool:
        together = list(pool.map(lambda c: ask(pin("F1", c)), ["auto", "out"] * 3))
    assert together == alone * 3


@pytest.mark.parametrize("change, says", [
    (lambda s: s.update(start="2026-10-06"), "Monday"),
    (lambda s: s["team"].append(s["team"][0]), "Two people"),
    (lambda s: s["work"][0].update(hours=0), "greater than 0"),
    (lambda s: s["work"][0].update(owner="Nobody"), "not on the team"),
    (lambda s: s["work"][0].update(needs=["P99"]), "not in the list"),
    (lambda s: s["work"].clear(), "at least 1"),
])
def test_a_wrong_sprint_is_refused_with_the_reason(change, says):
    assert says in ask(change, status=422)["detail"]


@pytest.mark.parametrize("name, text, says", [
    ("manifest.json", "{", "not valid JSON"),
    ("manifest.json", '{"nodes": {"a": 1}}', "shape dbt writes"),
    ("manifest.json", '{"nodes": {}}', "deadline"),
    ("task_instances.csv", "a,b\n1,2", "missing column"),
    ("oncall_log.csv", "run_date,task,engineer,hours\n2026-09-01,x", "engineer are both needed"),
    ("closed_tickets.csv", "", "Still needed"),
])
def test_a_wrong_file_is_refused_with_the_reason(name, text, says):
    assert says in ask(files=SAMPLE["files"] | {name: text}, status=422)["detail"]


def test_too_much_data_is_refused():
    assert "4 MB" in ask(files=SAMPLE["files"] | {"oncall_log.csv": "x" * 4_100_000}, status=413)["detail"]


def test_everyone_away_and_an_empty_log_still_give_an_answer():
    def away(s):
        for p in s["team"]:
            p["off"] = json.loads(json.dumps(ask()["days"]))
    a = ask(away)
    assert a["summary"]["kept"] == 0 and a["summary"]["team_hours"] == 0
    quiet = ask(files=SAMPLE["files"] | {"oncall_log.csv": "run_date,task,engineer,hours\n"})
    assert quiet["summary"]["repair_hours"] == 0 and quiet["causes"]
