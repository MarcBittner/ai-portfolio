import pytest
from fastapi.testclient import TestClient

from cutover.main import app

client = TestClient(app)


def run(status=200, **q):
    r = client.post("/api/run", json=q)
    assert r.status_code == status, r.text
    return r.json()


def follow(r):
    assert r["verdict"]["fix"], r["verdict"]
    return run(plan=r["plan"] | r["verdict"]["fix"])


def test_the_guided_path():
    draft = run()
    assert (draft["verdict"]["kind"], draft["wrong"]["move"], draft["today"]["answers"]) == ("wrong", 1202, 2523)
    assert draft["verdict"]["fix_label"] == "Recognise a claim by number and version" and draft["verdict"]["after"] == 262
    second = follow(draft)
    assert (second["wrong"]["move"], second["verdict"]["fix_label"]) == (262, "Write to both before the copy starts")
    third = follow(second)
    assert (third["wrong"]["move"], third["verdict"]["kind"], third["verdict"]["fix_label"]) == (0, "blind", "Compare until Wed 18 Nov")
    good = follow(third)
    assert good["verdict"]["kind"] == "go" and good["answers"] == {"old": 1680, "new": 843} and good["changes_total"] == 70
    assert all(c["new"] == c["right"] != c["old"] for c in good["changes"])
    assert good["wrong"]["old"] < good["today"]["wrong"]
    going_back = run(plan=good["plan"] | {"stop": 21, "back": 24})
    assert going_back["verdict"]["kind"] == "wrong" and going_back["causes"][0]["id"] == "stopped"
    assert follow(going_back)["verdict"]["kind"] == "back"


def test_a_dead_copy_job_only_hurts_without_a_key():
    good = run()["plan"] | {"dual": 2, "key": "version", "first": 17, "all": 19, "stop": 24, "dies": True}
    assert run(plan=good)["verdict"]["kind"] == "go"
    assert run(plan=good | {"key": "none"})["wrong"]["move"] == 840
    assert run(plan=good | {"key": "none", "dies": False})["wrong"]["move"] == 287


def test_going_back_after_the_old_service_stopped_gives_wrong_answers():
    good = run()["plan"] | {"dual": 2, "key": "version", "first": 17, "all": 19, "stop": 24}
    r = run(plan=good | {"back": 26})
    assert r["wrong"]["move"] == 33 and [d["name"] for d in r["days"]][25] == "Fri 27 Nov"


def test_the_same_plan_gives_the_same_answer_whoever_asked_in_between():
    first = run()
    run(plan=first["plan"] | {"source": "balances"})
    assert run() == first


def test_the_trace_names_the_claims_the_new_service_has_wrong():
    text = ("time,type,claim,version,member,service_year,deductible,out_of_pocket\n2026-10-05 09:00,claim,A1,1,X-1,2026,300,300\n"
            "2026-11-12 09:00,claim,A1,2,X-1,2026,200,250\n2026-11-05 09:00,claim,B1,1,X-1,2026,50,50\n2026-11-14 09:00,lookup,,,X-1,,,\n")
    t = client.post("/api/member", json={"member": "X-1", "claims": text}).json()
    # the draft copies from the 4th and writes to both from the 6th, so B1 of the 5th is in neither; it knows claims by number, so A1 stays at 300
    assert [(x["claim"], x["right"], x["has"]) for x in t["ledger"]] == [("B1", [5000, 5000], None), ("A1", [20000, 25000], [30000, 30000])]
    good = run()["plan"] | {"dual": 3, "key": "version"}
    assert client.post("/api/member", json={"member": "X-1", "claims": text, "plan": good}).json()["ledger"] == []


def test_a_member_is_traced_through_both_services():
    r = run()
    who = r["people"][0]["member"]
    t = client.post("/api/member", json={"member": who}).json()
    asked = [x for x in t["lines"] if x["kind"] == "lookup"]
    assert sum(bool(x["wrong"]) for x in asked) == r["people"][0]["answers"]
    assert client.post("/api/member", json={"member": "F999-1"}).status_code == 404


@pytest.mark.parametrize(("change", "part"), [
    ({"first": 9, "all": 5}, "before everyone"), ({"dual": 0}, "dual"), ({"rate": 0}, "rate"), ({"key": "x"}, "key"), ({"back": 2}, "Going back")])
def test_a_plan_that_makes_no_sense_is_refused_in_words(change, part):
    assert part in run(422, plan=run()["plan"] | change)["error"]


def test_large_and_unknown_requests():
    assert client.post("/api/run", content=b"x" * 800_001).status_code == 413
    assert client.get("/api/nothing").status_code == 404
    assert client.get("/health").status_code == 200


def test_the_sample_claims_can_be_read_back_and_are_not_kept_by_a_cache():
    r = client.get("/api/sample-claims")
    assert r.headers["cache-control"] == "private, no-store"
    own = run(claims=r.text)
    assert own["members"] >= 5 and own["wrong"]["move"] > 0


HEAD = "time,type,claim,version,member,service_year,deductible,out_of_pocket\n"


def test_own_claims_by_hand():
    text = HEAD + "2026-10-01 10:00,claim,A,1,X-1,2026,100,100\n2026-11-05 08:00,claim,B,1,X-1,2026,40,40\n"
    # the draft copies on 4 Nov and writes to both from 6 Nov, so B is lost. X is asked at noon each day.
    r = run(claims=text)
    assert r["causes"] == [{**r["causes"][0], "id": "gap"}] and r["wrong"]["move"] in (19, 21)
    assert r["changes"][0]["old"] == [136000, 586000] and r["changes"][0]["new"] == [140000, 590000]


@pytest.mark.parametrize(("text", "part"), [
    ("", "Paste some claims"), ("a,b\n1,2", "Not there: time"), (HEAD, "no claim"), (HEAD + "yesterday,claim,A,1,X-1,2026,1,1", "line 2: time"),
    (HEAD + "2026-11-05,claim,A,1,X:1|,2026,1,1", "member must be"), (HEAD + "2026-11-05,claim,A,1,X-1,2026,-5,1", "amounts like"),
    (HEAD + "2026-11-05,claim,A,0,X-1,2026,5,1", "version must"), (HEAD + "2027-11-05,claim,A,1,X-1,2026,5,1", "lie between"),
    (HEAD + "2026-11-05,visit,A,1,X-1,2026,5,1", "type must")])
def test_faults_in_own_claims_name_the_line(text, part):
    assert part in run(422, claims=text)["error"]


def test_a_plan_that_passes_only_because_no_claim_comes_at_the_weekend_is_held():
    good = run()["plan"] | {"dual": 2, "key": "version", "first": 17, "all": 19, "stop": 24}
    r = run(plan=good | {"copy": 6, "dual": 7})  # the list is taken on Saturday, both are written from Sunday
    assert (r["wrong"]["move"], r["verdict"]["kind"], r["verdict"]["fix_label"]) == (0, "luck", "Write to both before the copy starts")
    assert "DO NOT USE" in r["runbook"] and follow(r)["verdict"]["kind"] == "go"


@pytest.mark.parametrize("second", ["2026-11-05,claim,A,2,X-2,2026,5,5", "2026-11-05,claim,A,2,X-1,2025,5,5"])
def test_a_correction_for_another_member_or_year_is_refused(second):
    assert "line 3: claim A was for X-1 in 2026" in run(422, claims=HEAD + "2026-11-04,claim,A,1,X-1,2026,5,5\n" + second)["error"]


@pytest.mark.parametrize("change", [
    {"dual": 6, "copy": 4, "source": "balances", "rate": 30, "dies": True, "key": "version"},  # no single change helps
    {"dual": 3, "copy": 3, "rate": 120, "first": 6, "all": 28, "stop": None, "back": 10, "key": "version"},  # held back by going back
    {"dual": 3, "copy": 8, "rate": 30, "dies": True, "first": 20, "all": 21, "stop": None, "key": "version"}])  # the copy ends too late to compare
def test_a_held_plan_offers_a_change_that_is_accepted_or_says_what_to_do(change):
    r = run(plan=run()["plan"] | change)
    for _ in range(8):
        if not r["verdict"]["fix"]:
            break
        r = follow(r)
    v = r["verdict"]
    assert v["kind"] in ("go", "back") or "tart the copy earlier" in v["text"], v
