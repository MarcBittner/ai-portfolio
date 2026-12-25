import base64
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from sheetrules import ideas
from sheetrules.main import SAMPLE, app, large, sample_table

client = TestClient(app, raise_server_exceptions=False)


def ask(path, **body):
    return client.post(f"/api/{path}", json=body)


def accept_all():
    rules, notes = [], []
    while top := ask("study", rules=rules).json()["suggestions"]:
        r = ask("add", rules=rules, rule=top[0]["rule"]).json()
        rules = r["rules"]
        notes.append(r["note"])
    return rules, notes


def test_first_screen_numbers():
    s = ask("study").json()
    assert (s["total"], s["before"], s["typed"]) == (184, 102, 91)
    assert s["proof"] == 5 * 184 - 91 and s["unread"] == {}
    assert s["suggestions"][0]["words"] == "When Customer is Harbor Cranes, Price is 6% lower than the formula"


def test_guided_path_ends_with_four_rows_for_a_person():
    rules, _ = accept_all()
    s = ask("study", rules=rules).json()
    assert len(rules) == 5 and s["right"] == 180
    assert {(w["row"], w["gaps"][0]["column"]) for w in s["wrong"]} == {
        (57, "Price"), (107, "Price"), (110, "Price"), (157, "Approver")}


def test_a_rule_the_history_cannot_settle_shows_the_other_reading():
    rules, _ = accept_all()
    before = [r for r in rules if r["value"] != "Plant director"]
    s = ask("study", rules=before).json()["suggestions"][0]
    assert s["words"] == "When Price is at least 50,000, Approver is Plant director"
    assert [t["words"] for t in s["twins"]] == ["When Cost is at least 35,000, Approver is Plant director"]
    assert s["gap"]["under"] < 50_000 <= s["gap"]["over"]


def test_the_contract_rule_goes_above_the_rush_rule():
    by = {s["words"].split(",")[0]: s["rule"] for s in ask("study").json()["suggestions"]}
    rush, contract = by["When Rush is Yes"], by["When Customer is Harbor Cranes"]
    r = ask("add", rules=[rush], rule=contract).json()
    assert r["rules"] == [contract, rush] and "Placed above \"When Rush is Yes" in r["note"]
    assert ask("add", rules=r["rules"], rule=rush).status_code == 422


BASE = {"Customer": "Mesa Pumps", "Product line": "Brackets", "Ship to": "Domestic", "Rush": "No", "Qty": 10,
        "Unit cost": 100}


def test_trying_the_new_app_by_hand():
    rules, _ = accept_all()
    # 10 x 100 = 1,000 cost, 35% markup: 1,350. Rush adds 15%: 1,552.5.
    plain = ask("try", rules=rules, inputs=BASE).json()
    assert {v["column"]: v["value"] for v in plain["values"]}["Price"] == 1350 and plain["steps"] == []
    rush = ask("try", rules=rules, inputs={**BASE, "Rush": "Yes"}).json()
    assert {v["column"]: v["value"] for v in rush["values"]}["Price"] in (1552, 1553)
    # Rush to Mexico never happened in the history: the app must not pretend to know.
    both = ask("try", rules=rules, inputs={**BASE, "Rush": "Yes", "Ship to": "Mexico"}).json()["steps"][0]
    assert both["seen"] == 0 and len(both["others"]) == 1
    # A person answers the open question: both count, 1.08 x 1.15 = 1.242, and 1,350 x 1.242 = 1,676.7.
    told = next(a for a in both["answers"] if a["label"] == "Both count: 24.2% higher")
    placed = ask("add", rules=rules, rule=told["rule"]).json()
    assert "narrower case" in placed["note"]
    again = ask("try", rules=placed["rules"], inputs={**BASE, "Rush": "Yes", "Ship to": "Mexico"}).json()
    assert {v["column"]: v["value"] for v in again["values"]}["Price"] == 1677 and again["steps"][0]["answers"] == []
    assert ask("study", rules=placed["rules"]).json()["right"] == 180
    contract = ask("try", rules=rules, inputs={**BASE, "Rush": "Yes", "Customer": "Harbor Cranes"}).json()["steps"][0]
    assert contract["seen"] > 0


@pytest.mark.parametrize(("change", "says"), [({"Qty": ""}, "Fill in Qty"), ({"Qty": "ten"}, "Qty must be a number"),
                                              ({"Qty": "nan"}, "Qty must be a number")])
def test_missing_or_wrong_input_is_named(change, says):
    r = ask("try", inputs={**BASE, **change})
    assert r.status_code == 422 and says in r.json()["detail"]


def test_the_form_asks_only_for_what_the_rules_need():
    rules, _ = accept_all()
    names = lambda rs: [f["column"] for f in ask("form", rules=rs).json()["fields"]]
    assert names([]) == ["Product line", "Qty", "Unit cost"]
    assert names(rules) == ["Customer", "Product line", "Ship to", "Rush", "Qty", "Unit cost"]


def test_an_uploaded_copy_gives_the_same_answer_and_downloads_are_not_kept_by_caches():
    f = client.get("/api/sample-workbook")
    assert f.headers["cache-control"] == "private, no-store" and f.content == SAMPLE.read_bytes()
    mine, ours = ask("study", file=base64.b64encode(f.content).decode()).json(), ask("study").json()
    assert mine == ours


@pytest.mark.parametrize("body", [{"file": "%%%"}, {"file": base64.b64encode(b"hello").decode()}, {"file": ""},
                                  {"sheet": "Nope"}, {"rules": [{"target": "x"}]}])
def test_bad_requests_get_a_reason(body):
    r = ask("study", **body)
    assert r.status_code == 422 and len(r.json()["detail"]) > 10


def test_too_large():
    assert ask("study", file="A" * 3_100_000).status_code == 413


def reply(*rules):
    return lambda messages, seconds: ("Sure! " + json.dumps({"rules": list(rules)}), "test model")


def test_model_ideas_are_measured_before_they_are_shown():
    good = {"target": "Price", "when": [["Ship to", "is", "Mexico"]], "effect": "times", "value": 1.08}
    wrong = {"target": "Price", "when": [["Ship to", "is", "Canada"]], "effect": "times", "value": 1.08}
    ghost = {"target": "Price", "when": [["Weather", "is", "bad"]], "effect": "times", "value": 2}
    out = ideas.judge(sample_table(None), [], *ideas.consult("{}", reply(good, wrong, ghost, "junk")))
    assert [len(m["fixes"]) for m in out["kept"]] == [17] and len(out["refused"]) == 3


@pytest.mark.parametrize("error", [httpx.ReadTimeout("slow"), RuntimeError("offline"), KeyError("choices")])
def test_model_gone(error):
    def chat(messages, seconds):
        raise error
    assert ideas.consult("{}", chat) is None


def test_a_slow_model_does_not_hold_up_other_visitors(monkeypatch):
    free = []

    def chat(messages, seconds):
        free.append(large.acquire(blocking=False))
        if free[-1]:
            large.release()
        return '{"rules": []}', "test model"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setattr(ideas, "gateway", chat)
    mine = base64.b64encode(SAMPLE.read_bytes()).decode()
    assert "test model had 0 ideas" in ask("ideas", file=mine).json()["note"] and free == [True]


def test_no_model_and_dead_address(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "No model is connected" in ask("ideas").json()["note"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = ask("ideas")
    assert r.status_code == 200 and "did not answer" in r.json()["note"]


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_two_visitors_at_once_get_their_own_answer():
    t = sample_table(None)

    def visitor(qty):
        row = {"Product line": "Shafts", "Qty": qty, "Unit cost": 100}
        return [t.run(row.get, [], 999)[0]["Cost"] for _ in range(1500)] == [qty * 100] * 1500
    before = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        with ThreadPoolExecutor(4) as pool:
            assert all(pool.map(visitor, [1, 2, 3, 4]))
    finally:
        sys.setswitchinterval(before)


def test_rules_that_never_met_are_questions_until_a_person_answers():
    rules, _ = accept_all()
    asked = ask("study", rules=rules).json()["questions"]
    assert [q["words"] for q in asked] == [
        "Customer is Harbor Cranes and Ship to is Mexico", "Ship to is Mexico and Rush is Yes",
        "Product line is Pressure vessels and Price is at least 50,000"]
    assert [a["label"] for a in asked[1]["answers"]] == ["Both count: 24.2% higher", "Only 8% higher", "Only 15% higher"]
    assert [a["label"] for a in asked[2]["answers"]] == ["Quality lead", "Plant director"]
    # Each answer settles its question for good and raises no new one, also when the first rule stays on top.
    for q in asked:
        rules = ask("add", rules=rules, rule=q["answers"][-2]["rule"]).json()["rules"]
    after = ask("study", rules=rules).json()
    assert after["questions"] == [] and after["right"] == 180
    both = ask("try", rules=rules, inputs={**BASE, "Rush": "Yes", "Ship to": "Mexico"}).json()
    assert both["steps"][0]["others"] == [] and both["values"][2]["value"] == 1458  # 1,350 x 1.08


@pytest.mark.parametrize("number", ["1e999", "-1e999", "NaN", "1" + "0" * 400, "1e300"])
def test_numbers_no_sheet_holds_are_refused_in_plain_words(number):
    body = '{"rules": [{"target": "Price", "when": [["Rush", "is", "Yes"]], "effect": "times", "value": 0}]}'.replace("0", number)
    r = client.post("/api/study", content=body, headers={"content-type": "application/json"})
    assert r.status_code == 422 and "number" in r.json()["detail"] and "float" not in r.json()["detail"]


def test_a_body_without_a_length_is_refused():
    r = client.post("/api/study", content=iter([b"{}"]), headers={"content-type": "application/json"})
    assert r.status_code == 411
