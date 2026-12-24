"""The sample, the reader's own input, and the backfill in a real PostgreSQL."""
import os
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from identityrollout.main import app

client = TestClient(app)


@pytest.fixture
def ask():
    return client.get("/api/sample").json()


def post(ask, path="/api/review", **change):
    return client.post(path, json={**ask, **change})


def agree(ask):
    return [{**p, "agreed": True} for p in ask["partners"]]


def verdicts(got):
    return {" + ".join(g["partners"]): g["verdict"] for g in got["groups"]}


def test_the_guided_path_changes_the_advice(ask):
    first = post(ask).json()
    assert verdicts(first) == {"Cobalt Mobile": "go", "Fern Refurb + Harbor Takeback": "hold",
                               "Juniper Protect + Northline Repair": "hold"}
    agreed = post(ask, partners=agree(ask)).json()
    assert verdicts(agreed)["Fern Refurb + Harbor Takeback"] == "go"
    assert verdicts(agreed)["Cobalt Mobile"] == "hours"
    more = post(ask, partners=agree(ask), hours=8).json()
    assert verdicts(more)["Cobalt Mobile"] == "go"


def test_releasing_half_the_rule_leaves_the_split_phones_split(ask):
    v = {x["name"]: x for x in post(ask).json()["variants"]}
    assert v["Live rule"]["second_records"] == v["Repairs only"]["second_records"] == 7
    assert v["All three"]["second_records"] == 0
    half = post(ask, rule={"follow_repairs": True, "label_is_housing": False, "hold_bad_digit": False}).json()
    assert set(verdicts(half).values()) == {"worse"}


def test_events_kept_plus_held_is_every_event(ask):
    got = post(ask).json()
    assert got["events"] == len(ask["events"].strip().splitlines()) - 1


@pytest.mark.parametrize(("text", "says"), [
    ("", "empty"),
    ("a,b\n1,2", "lacks event"),
    ("event,at,partner,kind,imei\n", "no event below"),
    ("event,at,partner,kind,imei\n1,yesterday,P,intake,001010000000016", "Line 2: at is not a date"),
    ("event,at,partner,kind,imei\n1,2026-11-09T10:00,P,repair,001010000000016", "old_imei"),
    ("event,at,partner,kind,imei\n1,2026-11-09T10:00,P,test,001010000000016", "pass or fail"),
    ("event,at,partner,kind,imei\n1,2026-11-09T10:00,P,intake,12", "14 to 16 digits"),
    ("event,at,partner,kind,imei\n'); drop,2026-11-09T10:00,P,intake,001010000000016", "letters, digits"),
    ("event,at,partner,kind,imei\n" + "1,2026-11-09T10:00,P,intake,001010000000016\n" * 2, "twice"),
    ("event,at,partner,kind,imei\n1,2026-11-09T10:00+01:00,P,intake,001010000000016", "time zone"),
])
def test_bad_log_says_what_and_where(ask, text, says):
    got = post(ask, events=text)
    assert got.status_code == 422
    assert says in " ".join(got.json()["errors"])


def test_too_long_and_misplaced_dates_are_refused(ask):
    assert post(ask, events="x" * 700_000).status_code == 413
    assert post(ask, release="2027-01-01").json()["errors"] == ["The release day is before today."]
    assert post(ask, hours=-1).status_code == 422
    assert post(ask, partners=ask["partners"] * 2).json()["errors"] == ["A partner is listed twice."]
    future = [{**ask["partners"][0], "told_on": "2027-02-01"}]
    assert "after today" in post(ask, partners=future).json()["errors"][0]


def test_unknown_partner_gets_stated_default_terms(ask):
    got = post(ask, partners=[]).json()
    assert len(got["assumed"]) == 6
    assert all(g["verdict"] == "hold" for g in got["groups"])


def test_answers_are_not_cached(ask):
    assert post(ask).headers["cache-control"] == "private, no-store"
    assert post(ask, "/api/backfill").headers["cache-control"] == "private, no-store"


def test_no_backfill_while_everybody_waits(ask):
    assert post(ask, "/api/backfill", partners=[]).status_code == 409


SCHEMA = """DROP TABLE IF EXISTS record_event, record_alias, correction;
CREATE TABLE record_event (event_id text PRIMARY KEY, record_no text);
CREATE TABLE record_alias (old_no text PRIMARY KEY, record_no text NOT NULL);
CREATE TABLE correction (event_id text, action text, amount numeric, PRIMARY KEY (event_id, action));
"""


@pytest.mark.skipif(not (os.getenv("DATABASE_URL") and shutil.which("psql")), reason="needs PostgreSQL and psql")
def test_backfill_runs_once_stops_when_stale_and_can_be_undone(ask):
    def psql(sql):
        return subprocess.run(["psql", os.environ["DATABASE_URL"], "-qAt", "-f", "-"], input=sql,
                              capture_output=True, text=True)

    def state():
        return dict(r.split("|") for r in psql("SELECT * FROM record_event;").stdout.split())

    from identityrollout.parse import parse_events
    from identityrollout.review import LIVE, resolve
    live = resolve(parse_events(ask["events"]), LIVE).record
    rows = ",".join(f"('{k}','{v}')" for k, v in live.items())
    assert psql(SCHEMA + f"INSERT INTO record_event VALUES {rows};").returncode == 0
    assert state() == live

    change = {"partners": agree(ask), "hours": 8}
    got = post(ask, **change).json()
    forward, back = (post(ask, "/api/backfill", **change, undo=u).text for u in (False, True))
    released = {p for g in got["groups"] if g["verdict"] == "go" for p in g["phones"]}
    want = dict(live)
    for p in got["phones"]:
        if p["id"] in released:
            want |= {e["id"]: e["new"] or "" for e in p["events"]}

    assert psql(forward).returncode == 0
    assert state() == want != live
    assert int(psql("SELECT count(*) FROM record_alias;").stdout) > 0
    assert int(psql("SELECT count(*) FROM correction;").stdout) == sum(
        len(g[k]) for g in got["groups"] if g["verdict"] == "go" for k in ("withdraw", "paid_twice", "owed"))

    again = psql(forward)
    assert again.returncode != 0 and "nothing changed" in again.stderr
    assert state() == want

    assert psql(back).returncode == 0
    assert state() == live
    assert psql("SELECT count(*) FROM record_alias;").stdout.strip() == "0"

    a_record = next(e["live"] for p in got["phones"] if p["id"] in released for e in p["events"])
    psql(f"INSERT INTO record_event VALUES ('late-1', '{a_record}');")
    late = psql(forward)
    assert late.returncode != 0 and "1 newer events" in late.stderr
    assert state() == live | {"late-1": a_record}


def test_undo_leaves_other_corrections_of_the_same_event(ask):
    undo = post(ask, "/api/backfill", undo=True).text
    assert "DELETE FROM correction WHERE (event_id, action) IN (('1237', 'paid twice')" in undo


def test_script_names_retired_records_that_have_no_successor(ask):
    text = post(ask, "/api/backfill").text
    assert "-- No new number until a person has decided the held events: R-1149, R-1247" in text
    assert "('R-1028', 'R-1011')" in text


def test_more_partners_than_the_terms_can_hold_is_refused_with_a_reason(ask):
    lines = [f"{i},2026-11-09T10:00,P{i},intake,001010000000016" for i in range(61)]
    got = post(ask, events="event,at,partner,kind,imei\n" + "\n".join(lines), partners=[])
    assert got.status_code == 422
    assert got.json()["errors"] == ["The log names 61 partners. This page takes at most 60."]
