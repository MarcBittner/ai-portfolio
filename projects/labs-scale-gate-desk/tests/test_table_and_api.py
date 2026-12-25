import pytest
from fastapi.testclient import TestClient

from gatedesk.main import app
from gatedesk.sample import sample
from gatedesk.table import BadTable, from_csv, to_csv

client = TestClient(app)
HEAD = "name,asks,hub,benefit_k,target_pct,months,build_eng"


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def body(**calls):
    f = sample().model_dump()
    for b in f["bets"]:
        b["call"] = calls.get(b["id"].replace("-", "_"), "auto")
    return f


def rows(answer):
    return {r["id"]: r for r in answer["rows"]}


def test_a_table_comes_back_as_it_went_out():
    f = sample()
    back = from_csv(to_csv(f), f)
    assert [b.model_dump(exclude={"id"}) for b in back.bets] == [b.model_dump(exclude={"id"}) for b in f.bets]


def test_a_formula_in_a_name_is_not_run_by_a_spreadsheet_and_survives_the_trip():
    f = sample()
    f.bets[0].name = "=1+1"
    text = to_csv(f)
    assert "\n'=1+1," in text
    assert from_csv(text, f).bets[0].name == "=1+1"


def test_the_evidence_can_come_from_the_update_text():
    text = f"{HEAD},update\nNotes,transfer,West,500,20,2,1,Time fell from 10 hours to 7 hours on 50 cases.\n"
    b = from_csv(text, sample()).bets[0]
    assert (b.evidence.before, b.evidence.cases, b.evidence.owner_signed) == (10, 50, None)


@pytest.mark.parametrize("text, says", [
    ("", "Missing: name"),
    ("hello", "Missing: name"),
    (HEAD, "no bets"),
    (f"{HEAD}\nA,transfer,West,500,20,2", "Line 2 does not have 7 cells"),
    (f"{HEAD}\nA,launch,West,500,20,2,1", "Line 2, asks"),
    (f"{HEAD}\nA,transfer,West,much,20,2,1", "Line 2, benefit_k"),
    (f"{HEAD}\nA,transfer,West,nan,20,2,1", "Line 2, benefit_k"),
    (f"{HEAD}\nA,transfer,West,500,20,2,1\nA,transfer,West,500,20,2,1", "same id"),
    (f"{HEAD},needs\nA,transfer,West,500,20,2,1,rocket", "rocket"),
    (f"{HEAD},data\nA,transfer,West,500,20,2,1,East", "must stay East"),
    (f"{HEAD},colour\nA,transfer,West,500,20,2,1,red", "Unknown column: colour"),
    (HEAD + "\n" + "\n".join(f"b{i},transfer,West,500,20,2,1" for i in range(21)), "20"),
    (f'{HEAD}\n"A,transfer', "not a readable"),
])
def test_a_wrong_table_gets_a_reason(text, says):
    with pytest.raises(BadTable, match=says):
        from_csv(text, sample())


def test_the_sample_tells_the_story_the_page_tells():
    a = client.post("/api/plan", json=body()).json()
    r = rows(a)
    assert a["proven"]
    assert (r["study-reports"]["verdict"], r["study-reports"]["state"]) == ("continue", "trial")
    assert [i for i, x in r.items() if x["verdict"] == "stop"] == ["contract-redlines", "literature-watch"]
    assert {s["id"] for s in a["services"]} == {"audit-trail", "doc-search"}
    assert a["value_k"] > 2 * a["even"]["value_k"]


def test_a_promise_shows_its_price_and_who_moves():
    free = client.post("/api/plan", json=body()).json()
    a = client.post("/api/plan", json=body(study_reports="now")).json()
    w = a["without_calls"]
    assert w["value_k"] == pytest.approx(free["value_k"], rel=2e-4)
    assert a["value_k"] < w["value_k"] - 1000
    assert "study-reports" in [m["id"] for m in w["moved"]] and len(w["moved"]) > 2


def test_no_promise_brings_more_than_the_plan():
    best = client.post("/api/plan", json=body()).json()["value_k"]
    for b in sample().bets:
        a = client.post("/api/plan", json=body(**{b.id.replace("-", "_"): "now"})).json()
        assert a["value_k"] <= best * 1.0002


def test_a_promise_that_cannot_be_kept_is_a_conflict_with_a_reason():
    f = body(safety_intake="now")
    f["teams"]["West"]["have"]["qual"] = 2
    r = client.post("/api/plan", json=f)
    assert r.status_code == 409 and "validation engineers in West" in r.json()["detail"]


def test_new_evidence_changes_the_decision():
    f = body()
    f["bets"][0]["evidence"]["active_users"] = 90
    assert rows(client.post("/api/plan", json=f).json())["study-reports"]["verdict"] == "scale"


def test_the_sample_is_short_of_validation_engineers_not_of_app_engineers():
    today = client.post("/api/plan", json=body()).json()["value_k"]

    def gain(hub, skill):
        r = client.post("/api/hire", json={"portfolio": body(), "without_k": today, "hub": hub, "skill": skill})
        return r.json()["gain_k"]

    assert gain("West", "eng") == gain("East", "eng") == 0
    assert gain("East", "qual") > 100


def test_wrong_input_is_answered_in_words():
    assert client.post("/api/plan", json={}).status_code == 422
    f = body()
    f["bets"][2]["months"] = 0
    r = client.post("/api/plan", json=f)
    assert r.status_code == 422 and r.json()["detail"].startswith("bets 3 months")
    assert client.post("/api/plan", content=b"x" * 500_000).status_code == 413
    assert client.post("/api/plan", content=b"{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/read", json={"text": ""}).status_code == 422


def test_answers_are_not_stored_on_the_way():
    assert client.post("/api/export", json=body()).headers["cache-control"] == "private, no-store"
    assert client.get("/health").json() == {"ok": True}


def test_an_update_changed_in_the_table_is_read_again():
    f = sample()
    text = to_csv(f).replace("34 of the 140 target", "90 of the 140 target")
    assert from_csv(text, f).bets[0].evidence.active_users == 90


def test_the_gate_does_not_need_the_update_when_the_evidence_columns_are_filled():
    text = f"{HEAD},active_users,target_users\nNotes,transfer,West,500,20,2,1,8,10\n"
    assert from_csv(text, sample()).bets[0].evidence.active_users == 8
