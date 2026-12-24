import csv
import io

import pytest
from fastapi.testclient import TestClient

from askdesk.main import app

client = TestClient(app)


@pytest.fixture
def sample():
    return client.get("/api/sample").json()


def commit(plan, moves, **extra):
    return client.post("/api/commit", json={"plan": plan, "moves": moves, **extra})


def test_guided_path_ask_trade_commit_then_absence_and_recovery(sample):
    e = client.post("/api/evaluate", json={"plan": sample}).json()
    assert e["before"]["summary"]["broken"] == e["before"]["summary"]["fixed_missed"] == 0
    assert e["verdict"]["tone"] == "no" and e["sheet"]["fits"] and len(e["verdict"]["breaks"]) >= 1
    found = client.post("/api/options", json={"plan": sample}).json()
    best = found["options"][0]
    assert best["summary"]["fixed_missed"] == 0
    done = commit(sample, best["moves"]).json()
    assert all(i["state"] != "asked" for i in done["plan"]["items"])
    assert "Decision" in done["note"]

    broken = None
    for p in done["plan"]["people"]:
        if p["role"] == "Identity lead":
            p["out"] += ["2027-01-18", "2027-01-25"]
            broken = client.post("/api/evaluate", json={"plan": done["plan"]}).json()
    assert broken["verdict"]["tone"] == "no"
    repair = client.post("/api/options", json={"plan": done["plan"]}).json()["options"]
    assert repair[0]["summary"]["fixed_missed"] < broken["asked"]["summary"]["fixed_missed"]


def test_missing_a_fixed_date_needs_a_name_and_a_moved_date_is_recorded(sample):
    e = client.post("/api/evaluate", json={"plan": sample}).json()["asked"]
    refused = commit(sample, [])
    assert refused.status_code == 409 and "accept" in refused.json()["detail"]
    ok = commit(sample, [], accepted_by="Chief operating officer")
    assert ok.status_code == 200 and "Chief operating officer" in ok.json()["note"]
    ship = {i["id"]: i for i in e["items"]}
    for i in ok.json()["plan"]["items"]:
        old = next(x for x in sample["items"] if x["id"] == i["id"])
        moved = ship[i["id"]]["status"] == "late" and not i["fixed"]
        assert i["due"] == (ship[i["id"]]["ship"] if moved else old["due"])


def test_committing_work_with_no_ship_date_is_refused(sample):
    for p in sample["people"]:
        if p["role"] != "Identity lead":
            p["skills"].pop("Identity", None)
    r = commit(sample, [], accepted_by="Anyone")
    assert r.status_code == 409 and "no ship date" in r.json()["detail"]


def test_board_export_is_read_and_bad_rows_are_named(sample):
    text = client.get("/api/import/example").json()["csv"]
    r = client.post("/api/import", json={"plan": sample, "csv": text}).json()
    assert len(r["plan"]["items"]) >= 3 and r["skipped"] == []
    assert client.post("/api/evaluate", json={"plan": r["plan"]}).status_code == 200
    bad = ("ID,Work Item Type,Title,State,Area Path,Remaining Work,Parent,Target Date,Tags\n"
           "1,Feature,Portal,Active,Cloud,,,2/12/2027,fixed-date\n"
           "2,Task,Build,Active,Cloud\\Applications,20,1,,\n"
           "3,Task,Old,Closed,Cloud\\Applications,0,1,,\n"
           "4,Task,Mystery,Active,Cloud\\Finance,8,1,,\n"
           "5,Task,Unsized,Active,Cloud\\Data,,1,,\n"
           "6,Task,Orphan,Active,Cloud\\Data,8,99,,\n"
           "7,Feature,No date,Active,Cloud,,,,\n"
           "8,Task,SSO,Active,Cloud\\Identity,9.5,1,,after-2\n")
    r = client.post("/api/import", json={"plan": sample, "csv": bad}).json()
    assert [i["id"] for i in r["plan"]["items"]] == ["1"]
    one = r["plan"]["items"][0]
    assert one["fixed"] and one["due"] == "2027-02-12"
    assert [(t["id"], t["hours"], t["after"]) for t in one["tasks"]] == [("2", 20, []), ("8", 10, ["2"])]
    assert {s["row"] for s in r["skipped"]} == {5, 6, 7, 8}


@pytest.mark.parametrize("text", ["", "hello", "ID,Title\n1,x\n", "\x00\x01"])
def test_text_that_is_not_an_export_is_refused_in_words(sample, text):
    r = client.post("/api/import", json={"plan": sample, "csv": text})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_date_changes_export_opens_safely_in_a_spreadsheet(sample):
    for i in sample["items"]:
        i["title"] = "=HYPERLINK(1) " + i["title"]
    out = commit(sample, [], accepted_by="COO").json()["csv"]
    rows = list(csv.DictReader(io.StringIO(out)))
    assert rows and all(r["Title"].startswith("'=") for r in rows)
    assert set(rows[0]) == {"ID", "Work Item Type", "Title", "Target Date"}


def test_errors_are_plain_sentences(sample):
    sample["items"][0]["tasks"][0]["hours"] = -4
    r = client.post("/api/evaluate", json={"plan": sample})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert client.post("/api/evaluate", content=b"x" * 1_100_000).status_code == 413
    fresh = client.get("/api/sample").json()
    assert client.post("/api/evaluate", json={"plan": fresh, "moves": [{"kind": "pause", "item": "zz"}]}
                       ).status_code == 422
    assert client.get("/health").json() == {"status": "ok"}


def test_saying_no_leaves_the_promises_alone_and_explains_itself(sample):
    r = commit(sample, [], decline=True).json()
    assert [i["id"] for i in r["plan"]["items"]] == [i["id"] for i in sample["items"] if i["state"] != "asked"]
    assert "We say no" in r["note"] and "Statistical data call" in r["note"]


def test_one_visitor_cannot_change_what_another_sees(sample):
    sample["items"].clear()
    client.post("/api/evaluate", json={"plan": sample})
    assert client.get("/api/sample").json()["items"]


def test_a_no_compares_ship_dates_and_leaves_out_what_was_late_anyway(sample):
    # The runtime upgrade ships 3 Feb with and without the request, so a promise for the 1st is not its fault.
    late = next(i for i in sample["items"] if i["id"] == "4130")
    late["due"] = "2027-02-01"
    note = commit(sample, [], decline=True).json()["note"]
    assert "Statistical data call to state regulators: from Thu 28 Jan to Thu 4 Feb, promised Fri 29 Jan" in note
    assert late["title"] not in note


def test_the_request_cannot_be_paused_into_a_yes(sample):
    sample["items"][0]["fixed"] = False
    r = commit(sample, [{"kind": "pause", "item": "ask-1"}])
    assert r.status_code == 422 and "Say no" in r.json()["detail"]


def test_a_moved_promise_names_who_must_be_told(sample):
    note = commit(sample, [], accepted_by="COO").json()["note"]
    assert "from Fri 19 Feb to Wed 24 Feb. Tell Internal Audit." in note


def test_cancelling_a_booked_partner_reads_as_money_saved(sample):
    sample["partners"] = [{"item": "4120", "discipline": "Infrastructure"}]
    note = commit(sample, [{"kind": "pause", "item": "4120"}], accepted_by="COO").json()["note"]
    assert "What it costs: $2,640 less for partners" in note and "$-" not in note
