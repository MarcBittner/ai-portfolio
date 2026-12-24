"""Faults a reader could meet: full desks, wrong input, a crowded server, and words that say more than the plan does."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from helpers import eng, job, pkg, plan

from benchdesk import intake, main, search
from benchdesk.sample import SAMPLE

client = TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture
def sample():
    return client.get("/api/sample").json()


def detail(r):
    assert r.status_code == 422, r.text
    return r.json()["detail"]


def test_a_full_desk_says_so_instead_of_failing(sample):
    sample["committed"] += [{**sample["committed"][4], "id": f"x{i}", "customer": f"X{i}"} for i in range(24)]
    r = client.post("/api/commit", json={"plan": sample, "ask_id": "payments", "option": "behind"})
    assert "at most 30" in detail(r)
    assert "at most 30" in detail(client.post("/api/best-set", json={"plan": sample}))


def test_wrong_input_is_named_in_the_readers_words(sample):
    def said(change):
        p = client.get("/api/sample").json()
        change(p)
        return detail(client.post("/api/board", json={"plan": p}))
    assert said(lambda p: p["engineers"][0].update(hours=None)) == "Caio, hours: must be a number"
    assert said(lambda p: p["engineers"][0].update(hours=400)) == "Caio, hours: must be at most 60"
    assert said(lambda p: p["asks"][0].update(due="")) == "Quillmoor Mutual, due: must be a date"
    assert said(lambda p: p["asks"][0]["packages"][0].update(hours=-4)) == \
        "Quillmoor Mutual, Rate their filed examples, hours: must be more than 0"
    assert said(lambda p: p["rules"].update(switch_hours=99)) == "rules, switch hours: must be at most 20"


def test_a_later_date_is_not_called_the_earliest_when_a_harmful_plan_is_earlier():
    a = search.answer(SAMPLE, "tidewrack-claims")
    asked, best, _ = a["options"]
    assert asked["ask"]["finish"] < best["ask"]["finish"]
    assert a["headline"] == "Not by 29 Jan. It can be ready on 19 Feb without breaking a promise."


def test_nobody_with_time_is_not_blamed_on_a_promised_date():
    p = plan([eng("Ann", hours=0)], [], [job("proof", [pkg("rate", 30)], due="2027-01-22")])
    assert search.answer(p, "proof")["headline"] == "Nobody on the bench can finish this within a year."


def test_the_reply_names_what_slips_and_counts_what_moves():
    reply = search.answer(SAMPLE, "quillmoor")["reply"]
    assert "Marek and June will do the work, ready 22 Jan." in reply
    assert "Rating test harness slips from 5 Feb to 12 Feb." in reply
    for ask in SAMPLE.asks:
        reply = search.answer(SAMPLE, ask.id)["reply"]
        assert reply.count("has to move") <= 1


def test_the_same_question_asked_twice_at_once_is_worked_out_once():
    runs, gate = [], threading.Event()

    def slow():
        runs.append(1)
        gate.wait(5)
        return {"n": len(runs)}

    with ThreadPoolExecutor(4) as pool:
        out = [pool.submit(main.once, "test", SAMPLE, "", slow) for _ in range(4)]
        time.sleep(0.2)
        gate.set()
        assert [f.result() for f in out] == [{"n": 1}] * 4 and len(runs) == 1


def test_a_failed_search_is_not_remembered():
    def boom():
        raise RuntimeError("no")
    with pytest.raises(RuntimeError):
        main.once("fails", SAMPLE, "", boom)
    assert main.once("fails", SAMPLE, "", lambda: {"ok": 1}) == {"ok": 1}


def test_long_searches_do_not_hold_up_a_short_one():
    gate = threading.Event()
    with ThreadPoolExecutor(4) as pool:
        waits = [pool.submit(main.once, "best", SAMPLE, f"t{i}", lambda: gate.wait(5) and {}) for i in range(3)]
        time.sleep(0.1)
        quick = pool.submit(main.once, "answer", SAMPLE, "quick", lambda: {"ok": 1})
        try:
            assert quick.result(timeout=2) == {"ok": 1}
        finally:
            gate.set()
        assert all(w.result() == {} for w in waits)


@pytest.mark.parametrize("words,value", [("$1.5 million", 1_500_000), ("$90k", 90_000), ("$250,000", 250_000),
                                         ("$40 thousand", 40_000), ("$2M", 2_000_000)])
def test_amounts(words, value):
    assert intake.read(f"Fennel Creek Mutual need rating by June 1, worth {words}.", SAMPLE)["draft"]["value"] == value


def test_what_the_desk_assumed_about_a_pasted_ask_is_said():
    said = " ".join(intake.read("Fennel Creek Mutual need rating by June 1.", SAMPLE)["questions"])
    assert "counted as $0" in said and "US Central" in said


def test_a_flat_no_still_comes_with_a_reply():
    p = plan([eng("Ann")], [], [job("proof", [pkg("adjust", 30, skill="claims")], due="2027-01-22")])
    a = search.answer(p, "proof")
    assert a["verdict"] == "no"
    assert a["reply"] == ("Proof, proof:\nMy answer is no for 22 Jan. "
                          "Nobody on the bench does claims, which 'adjust' needs.")


def test_a_sheet_without_time_zones_puts_bench_and_customers_in_the_same_one():
    work = ("customer,title,status,kind,date_type,due,package,skill,hours,owner,customer_facing\n"
            "Oak,Auto,committed,implementation,fixed,2027-02-01,Review,rating,10,Ann,yes")
    r = client.post("/api/sheets/import", json={"start": "2027-01-04", "bench": "name,lead\nAnn,rating", "work": work})
    assert client.post("/api/board", json={"plan": r.json()}).json()["broken"] == 0
