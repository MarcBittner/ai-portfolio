import re
from pathlib import Path

from claimworker import admin, rules, store


def call(client, cid="call-1"):
    s = client.get("/api/state").json()
    return next(c for c in s["calls"] if c["id"] == cid)


def ready(client, cid="call-1"):
    assert client.post(f"/api/calls/{cid}/read").status_code == 200
    if call(client, cid)["decision"]["outcome"] == "ask":
        assert client.post(f"/api/calls/{cid}/ask").status_code == 200


def finish(client, cid="call-1", fault="none"):
    return client.post(f"/api/calls/{cid}/finish", json={"fault": fault})


def test_clean_write_gives_one_number(client):
    ready(client)
    assert finish(client).status_code == 200
    c = call(client)
    assert c["status"] == "authorized" and c["number"] in c["say"] and "$876.00" in c["say"]
    assert finish(client).status_code == 409
    assert len(admin.all_rows()) == 1


def test_lost_reply_is_recovered_without_a_second_authorization(client):
    ready(client)
    assert finish(client, fault="lost_reply").status_code == 424
    c = call(client)
    assert (c["status"], c["number"]) == ("unknown", None)
    assert "Do not start" in c["say"]
    assert finish(client).status_code == 409
    assert client.post("/api/calls/call-1/recover").status_code == 200
    rows = admin.all_rows()
    assert len(rows) == 1 and call(client)["number"] == rows[0]["number"]


def test_write_that_never_arrived_is_sent_once_more(client):
    ready(client)
    assert finish(client, fault="not_saved").status_code == 424
    assert admin.all_rows() == []
    assert client.post("/api/calls/call-1/recover").status_code == 200
    assert len(admin.all_rows()) == 1 and call(client)["status"] == "authorized"
    assert client.post("/api/calls/call-1/recover").status_code == 409


def test_saved_amount_that_differs_goes_to_a_person(client):
    ready(client)
    finish(client, fault="not_saved")
    admin.create("VSC-20418", "7731", ["water_pump"], 100)
    client.post("/api/calls/call-1/recover")
    assert call(client)["status"] == "referred" and len(admin.all_rows()) == 1


def test_second_call_about_the_same_repair(client):
    ready(client)
    ready(client, "call-2")
    finish(client, fault="lost_reply")
    # The first write may or may not exist, so the second call must not write either.
    assert finish(client, "call-2").status_code == 409
    client.post("/api/calls/call-1/recover")
    assert finish(client, "call-2").status_code == 200
    c = call(client, "call-2")
    assert c["status"] == "duplicate" and c["number"] == call(client)["number"]
    assert len(admin.all_rows()) == 1


def test_denial_and_referral_write_nothing_to_the_administrator(client):
    for cid, status in (("call-3", "denied"), ("call-4", "referred"), ("call-5", "referred")):
        ready(client, cid)
        assert finish(client, cid).status_code == 200
        assert call(client, cid)["status"] == status
    assert admin.all_rows() == []


def test_steps_out_of_order_and_bad_input(client):
    assert finish(client).status_code == 409
    assert client.post("/api/calls/call-1/ask").status_code == 409
    client.post("/api/calls/call-1/read")
    assert finish(client).status_code == 409
    assert client.post("/api/calls/nope/read").status_code == 404
    assert finish(client, fault="explode").status_code == 422


def test_replay_compares_with_the_adjudicators(client):
    r = client.post("/api/replay").json()
    assert [x["verdict"] for x in r["rows"]] == ["same", "same", "amount", "handed", "same", "handed"]
    assert r["summary"] == {"same": 3, "amount": 1, "handed": 2, "wrong": 0}
    assert r["rows"][2]["difference"] == -28500


def test_reset(client):
    ready(client)
    finish(client)
    client.post("/api/reset")
    assert call(client)["status"] == "open" and call(client)["reading"] is None and admin.all_rows() == []
    assert client.get("/health").status_code == 200


def test_saved_parts_that_differ_go_to_a_person_even_at_the_same_amount(client):
    ready(client)
    finish(client, fault="not_saved")
    admin.create("VSC-20418", "7731", ["engine"], 87600)
    client.post("/api/calls/call-1/recover")
    assert call(client)["status"] == "referred" and len(admin.all_rows()) == 1


def test_a_new_visitor_does_not_land_in_an_old_half_finished_demo(client, monkeypatch):
    ready(client)
    monkeypatch.setattr(store, "changed", store.changed - store.IDLE_SECONDS + 60)
    assert call(client)["reading"] is not None
    monkeypatch.setattr(store, "changed", store.changed - 120)
    assert call(client)["reading"] is None


def test_every_clause_that_is_cited_can_be_read(client):
    source = Path(rules.__file__).read_text()
    cited = set(re.findall(r'"(\d(?:\([a-e]\))?)"[,)]', source))
    assert len(cited) == 14 and cited == set(client.get("/api/state").json()["clauses"])


def test_replay_shows_the_call_and_the_sum_behind_each_amount(client):
    row = client.post("/api/replay").json()["rows"][2]
    assert any("88,205" in s for s in row["said"])
    assert [(x["hours_paid"], x["paid"]) for x in row["lines"]] == [(2.6, 59500), (1.9, 38100)]
    assert sum(x["paid"] for x in row["lines"]) - row["deductible"] == row["worker_total"] == 87600


def test_answers_are_not_stored_by_a_cache_in_between(client):
    assert client.get("/api/state").headers["cache-control"] == "private, no-store"
