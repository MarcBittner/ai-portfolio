import csv
import io
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from testlearning import brief, desk, gate, learn
from testlearning.ledger import dump, parse
from testlearning.main import app

client = TestClient(app)
CSV = desk.sample_csv()


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def post(path, status=200, **body):
    r = client.post(path, json={"csv": CSV} | body)
    assert r.status_code == status, r.text
    return r.json()


def test_the_win_library_and_the_learner_disagree_on_the_sample():
    d = post("/api/desk")
    assert d["store"]["name"] == "Home 1"
    assert d["library_pick"]["play"] == "Countdown timer on product page"
    assert d["library_pick"]["library_uplift"] > .3 and d["library_pick"]["uplift"] < 0
    assert d["rows"][0]["play"] == "Delivery date on product page" and d["rows"][0]["uplift"] > .03


def test_less_traffic_moves_value_from_uncertain_to_known_changes():
    def ratio(visitors):
        rows = {r["play"]: r for r in post("/api/desk", store={"name": "Home 1", "monthly_visitors": visitors})["rows"]}
        return rows["Pictures in search suggestions"]["gain"] / rows["Delivery date on product page"]["gain"]
    assert ratio(5000) < ratio(5_000_000)


def test_a_dear_build_drops_down_the_list():
    top = post("/api/desk")["rows"][0]["play"]
    assert post("/api/desk", changes={top: {"build_days": 120}})["rows"][0]["play"] != top


def record(**kw):
    n = {"planned_visitors": 400000, "visitors_a": 200000, "orders_a": 5200, "visitors_b": 200000, "orders_b": 5200}
    return post("/api/record", **({"play": "Delivery date on product page", "store": {"name": "Home 1"}} | n | kw))


def test_a_flat_result_lowers_the_estimate_here_most_and_elsewhere_less():
    r = record()
    own, *others = r["learned"]["moves"]
    assert own["store"] == "Home 1" and own["after"] < own["before"]
    assert all(abs(m["after"] - m["before"]) < abs(own["after"] - own["before"]) for m in others)
    assert next(x for x in client.post("/api/desk", json={"csv": r["csv"]}).json()["rows"]
                if x["play"] == "Delivery date on product page")["status"] != "test"


def test_a_broken_split_teaches_nothing_and_the_test_stays_open():
    r = record(visitors_b=180000, orders_b=5500)
    assert r["learned"]["reason"] == "split"
    assert all(m["before"] == m["after"] for m in r["learned"]["moves"])
    assert client.post("/api/desk", json={"csv": r["csv"]}).json()["rows"][0]["status"] == "test"


def test_a_private_store_keeps_its_result():
    r = record(store={"name": "Outdoor 3"}, orders_b=6500)
    own, *others = r["learned"]["moves"]
    assert own["after"] > own["before"] and all(m["before"] == m["after"] for m in others)


def test_replay_never_sees_the_day_it_predicts_or_later():
    ts = parse(CSV)
    whole = {s.test.test_id: s.guesses for s in gate.replay(ts, learn.Rules())}
    cut = sorted(ts, key=lambda t: t.ended)[:45]
    for s in gate.replay(cut, learn.Rules()):
        if s.test.test_id in whole:
            assert whole[s.test.test_id] == s.guesses


def test_gate_on_the_sample_and_with_each_rule_that_matters_off():
    assert post("/api/replay")["verdict"] == "release"
    leak = post("/api/replay", rules={"sharing": False})
    assert leak["verdict"] == "blocked" and leak["checks"][3]["state"] == "fail"
    assert post("/api/replay", rules={"split": False})["verdict"] == "blocked"


def fake(actual, learner, library=.2):
    t = parse(CSV)[0]
    return gate.Scored(t, actual, {"learner": learner, "library": library, "average": .1, "zero": 0.0}, -.05, .05, [])


def test_gate_answers_by_hand():
    # Learner exact, "always 0%" is off by 2 points each time; 24 of 30 inside is exactly 80%.
    rows = [fake(.02, .02) for _ in range(24)] + [fake(.06, .06) for _ in range(6)]
    assert gate.decide(rows)["verdict"] == "release"
    assert gate.decide(rows[:19])["verdict"] == "too_little"
    # As good as "always 0%": the gap straddles zero.
    luck = [fake(.02, .02 + d) for d in (.019, -.021) * 12] + [fake(.06, .06 + d) for d in (.059, -.061) * 3]
    assert gate.decide(luck)["verdict"] == "shadow"
    # Promises 3 points too much.
    assert gate.decide([fake(.0, .03) for _ in range(30)])["verdict"] == "blocked"


def note(text, play="Delivery date on product page"):
    return {c["name"]: c["ok"] for c in post("/api/check", play=play, text=text)["checks"]}


def test_the_rule_written_note_passes_its_own_checks_for_every_store_and_play():
    ts = parse(CSV)
    known = desk.stores(ts)
    for s in known:
        for row in desk.recommend(ts, s, learn.Rules()):
            b = brief.write(row, s, [k["name"] for k in known])
            assert all(c["ok"] for c in b["checks"]), (s["name"], b)


def test_the_note_check_catches_each_fault():
    good = post("/api/brief", play="Delivery date on product page")["text"]
    assert all(note(good).values())
    assert not note(good + " Others saw +33.3%.")["Every number is backed by the evidence"]
    assert not note(good + " Fashion 2 did it too.")["Names no other store"]
    assert not note(good + " It will lift sales.")["Promises nothing"]
    assert not note("Try \"Delivery date on product page\".")["Both ends of the range are stated"]
    left_out = next(e["test_id"] for r in post("/api/desk")["rows"] for e in r["evidence"] if not e["used"])
    assert not note(f"{good} See {left_out}.")["Cites tests this store may learn from"]


def test_a_wrong_sign_is_a_wrong_number():
    assert brief._same("4.3", 4.3) and brief._same("4", 4.3) and not brief._same("-4.3", 4.3)
    assert not brief._same("5", 4.3)


def test_a_count_cannot_pass_as_a_percentage():
    good = post("/api/brief", play="Delivery date on product page")["text"]
    # Six tests were used, so "6" is a fact and "6%" is not.
    assert note(good + " We read 6 tests.")["Every number is backed by the evidence"]
    for wrong in ("6%", "6 percent", "6 per cent", "6 pct"):
        assert not note(good + f" Expect {wrong}.")["Every number is backed by the evidence"], wrong


def test_one_tests_own_uplift_may_not_become_the_expectation():
    good = post("/api/brief", play="Delivery date on product page")["text"]
    assert "T026 (home, +8.0%)" in good and note(good)["Every number is backed by the evidence"]
    assert not note(good + " So expect +8.0%.")["Every number is backed by the evidence"]


def test_model_note_is_used_only_when_it_passes():
    ts = parse(CSV)
    s = next(x for x in desk.stores(ts) if x["name"] == "Home 1")
    row = desk.recommend(ts, s, learn.Rules())[0]
    good = brief.template(brief.facts(row, s))
    assert brief.write(row, s, ["Home 1"], ask=lambda f: good)["source"] == "model"
    b = brief.write(row, s, ["Home 1"], ask=lambda f: good + " Expect +25% for sure.")
    assert b["source"] == "rule" and "+25" in b["why"] and b["rejected"]["failed"]


@pytest.mark.parametrize("answer", [
    lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("down")),
    lambda *a, **k: httpx.Response(500, request=httpx.Request("POST", "http://x")),
    lambda *a, **k: httpx.Response(200, text="<html>", request=httpx.Request("POST", "http://x")),
    lambda *a, **k: httpx.Response(200, json=["not an object"], request=httpx.Request("POST", "http://x")),
    lambda *a, **k: httpx.Response(200, json={"choices": []}, request=httpx.Request("POST", "http://x")),
])
def test_a_dead_model_gives_the_rule_note_and_says_so(monkeypatch, answer):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(httpx, "post", answer)
    b = post("/api/brief", play="Delivery date on product page")
    assert b["source"] == "rule" and "did not answer" in b["why"]


def test_the_release_check_uses_the_words_and_signs_of_the_page():
    d = post("/api/replay")
    assert [m["name"] for m in d["methods"]][1] == "Average of past winners"
    said = d["text"] + " ".join(c["detail"] for c in d["checks"])
    assert "win library" not in said.lower() and not re.search(r"(?<!\w)-\d", said)


def test_wrong_input_is_answered_in_words():
    assert "Missing column" in client.post("/api/desk", json={"csv": "x"}).json()["problems"][0]
    assert post("/api/desk", 422, store={"name": "Nobody"})["problems"] == ["Nobody is not in the ledger"]
    assert "monthly visitors" in post("/api/desk", 422, store={"name": "Home 1", "monthly_visitors": -4})["problems"][0]
    assert post("/api/record", 422, play="Delivery date on product page", planned_visitors=10, visitors_a=5, orders_a=9,
                visitors_b=5, orders_b=1)["problems"] == ["Version A orders is more than its visitors"]


def test_a_ledger_of_ones_own_works_without_known_stores():
    rows = list(csv.reader(io.StringIO(CSV)))
    renamed = [rows[0], *(["X" + r[0], r[1], "Shop " + r[2], *r[3:]] for r in rows[1:])]
    own = "\n".join(",".join(r) for r in renamed)
    d = client.post("/api/desk", json={"csv": own}).json()
    assert d["store"]["assumed"] and d["store"]["monthly_visitors"] == 200000
    assert parse(dump(parse(CSV))) == parse(CSV)
