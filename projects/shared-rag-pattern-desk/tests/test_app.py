import json

import httpx
import pytest
from fastapi.testclient import TestClient

from patterndesk import notes
from patterndesk.main import app

client = TestClient(app)
TEAM = {"mode": "team"}


def same(value):
    return {"mode": "same", "value": value}


PROPOSAL = {"rights": same("on"), "versions": same("current"), "passage": same("paragraph"),
            "words": same("merged"), "floor": same("50")}
AGREED = {"rights": same("on"), "versions": TEAM, "passage": same("paragraph"), "words": TEAM, "floor": TEAM,
          "changes": {"Support": {"versions": "current"}}}


def evaluate(plan, **more):
    r = client.post("/api/evaluate", json={"plan": plan} | more)
    assert r.status_code == 200, r.text
    return r.json()


def team(result, name):
    return next(t for t in result["teams"] if t["team"] == name)


def advice(result, part):
    return next(a for a in result["advice"] if a["part"] == part)


def test_the_proposal_lifts_the_total_and_breaks_a_team():
    out = evaluate(PROPOSAL)
    assert (out["headline"]["own"], out["headline"]["plan"], out["headline"]["total"]) == (45, 46, 54)
    assert out["headline"]["code"] == "stop" and out["replay"]["overloaded"]
    contracts = team(out, "Contracts")
    assert (contracts["ownRight"], contracts["planRight"], contracts["mustFailing"]) == (11, 7, 2)
    lost = next(q for q in contracts["questions"] if q["question"].startswith("What was the liability limit"))
    # The 2023 page is filtered out, so the 2025 limit is given for a 2023 contract.
    assert (lost["own"]["doc"], lost["plan"]["doc"], lost["cause"]) == ("C2", "C1", ["versions"])


def test_the_way_out_needs_each_step():
    step = PROPOSAL | {"versions": TEAM}
    out = evaluate(step)
    assert team(out, "Contracts")["mustFailing"] == 0 and out["headline"]["worse"] == ["Contracts"]
    # Opening the filter for one team lets a replaced page back in for another.
    locked = next(q for q in team(out, "Support")["questions"] if q["question"].startswith("Login locked"))
    assert locked["state"] == "broken" and locked["plan"]["status"] == "replaced"
    assert team(out, "Support")["tip"]["part"] == "versions"
    done = evaluate(AGREED)
    assert (done["headline"]["code"], done["headline"]["plan"]) == ("go", 53)
    # Rights and passage are fixed once by the owner, 2 x 4 h. The teams keep 91 - 22 - 12 = 57 h.
    assert (done["replay"]["today_hours"], done["replay"]["owner_hours"], done["replay"]["team_hours"]) == (91, 8, 57)


def test_the_advice_follows_the_rest_of_the_plan():
    assert advice(evaluate(PROPOSAL), "passage")["mode"] == "same"
    # With old pages back in Support, one paragraph for all loses an answer there.
    assert advice(evaluate(PROPOSAL | {"versions": TEAM}), "passage")["mode"] == "team"
    assert advice(evaluate(AGREED), "passage")["mode"] == "same"


def test_no_owner_hours_makes_a_good_plan_a_bottleneck():
    assert evaluate(AGREED, owner_hours=0)["headline"]["code"] == "bottleneck"


def test_two_visitors_do_not_see_each_others_tables():
    tables = client.get("/api/sample").json()
    mine = tables | {"questions": tables["questions"].replace("E12,technician,F1", "E12,technician,F2")}
    assert team(evaluate(AGREED, tables=mine), "Field Service")["ownRight"] == 8
    assert team(evaluate(AGREED), "Field Service")["ownRight"] == 9


@pytest.mark.parametrize(
    ("table", "old", "new", "line", "says"),
    [
        ("teams", "Billing,on,", "Billing,maybe,", 2, "on, off"),
        ("teams", "Contracts,on", "Billing,on", 3, "twice"),
        ("questions", "customer,B1,30 days", "customer,B99,30 days", 2, 'no page "B99"'),
        ("changes", "1,Billing", "99,Billing", 2, "from 1 to 12"),
        ("work", ",18,", ",nan,", 2, "number"),
        ("documents", "team,id", "team,nr", 1, "Missing: id"),
        ("words", "Billing,credit,refund", "Billing,credit", 2, "2 cells"),
        ("words", "Billing,credit", '"Billing,credit', 13, "CSV"),
        ("words", "Billing,credit", "Billing,running time", 2, "one word"),
        ("words", "Billing,credit", "Billing,the", 2, "one word"),
    ],
)
def test_a_wrong_table_names_the_line(table, old, new, line, says):
    tables = client.get("/api/sample").json()
    tables[table] = tables[table].replace(old, new, 1)
    r = client.post("/api/evaluate", json={"plan": PROPOSAL, "tables": tables})
    assert r.status_code == 422
    assert (r.json()["table"], says in r.json()["message"]) == (table, True), r.json()
    assert r.json()["line"] == line


def test_bad_requests_stay_readable():
    assert client.post("/api/evaluate", content=b"x" * 500_000).status_code == 413
    assert "message" in client.post("/api/evaluate", json={"plan": PROPOSAL | {"floor": same("51")}}).json()
    r = client.post("/api/evaluate", json={"plan": PROPOSAL, "tables": {"teams": ""}})
    assert r.status_code == 422 and "missing" in r.json()["message"]
    assert client.post("/api/note", json={"plan": PROPOSAL, "team": "Nobody"}).status_code == 422


def note(name="Support", plan=AGREED):
    return client.post("/api/note", json={"plan": plan, "team": name}).json()


def test_the_note_names_the_question_the_hours_and_what_to_pause(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    got = note()
    text = " ".join(x["text"] for x in got["lines"])
    # 32 - 30 = 2 h free; 16 h in two weeks leaves 6 h a week missing, which only the tuning item covers.
    for part in ("8 today, 12 of 12", "16 hours", "2 hours free", "pause “Handover summary: tuning”"):
        assert part in text
    assert got["text"] is None and "No language model" in got["source"]
    assert "Do not move yet" in note("Contracts", PROPOSAL)["lines"][3]["text"]


GOOD = ("You are at 8 right answers today and 12 of 12 under this plan. Please set old versions to current pages only. "
        "The move takes 16 hours and you have 2 free, so I will ask for a pause of Handover summary: tuning.")


@pytest.mark.parametrize(
    ("text", "shown", "says"),
    [
        (GOOD, True, "Worded by a language model"),
        (GOOD + " That is a 40 percent gain.", False, "not in the facts (40)"),
        (GOOD + " It saves nineteen weeks.", False, "not in the facts (19)"),
        (GOOD.replace("12 of 12", "nearly all"), False, "left out “12”"),
        (GOOD.replace("Handover summary: tuning", "some work"), False, "left out “Handover"),
        (GOOD + " Billing is ahead of you.", False, "another team"),
        ("", False, "length"),
    ],
)
def test_code_decides_if_the_models_wording_is_shown(monkeypatch, text, shown, says):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test/v1")
    reply = {"choices": [{"message": {"content": json.dumps({"note": text})}}]}
    monkeypatch.setattr(notes.httpx, "post", lambda url, **k: httpx.Response(200, json=reply,
                                                                          request=httpx.Request("POST", url)))
    got = note()
    assert (got["text"] is not None, says in got["source"]) == (shown, True), got["source"]


def test_a_dead_model_address_leaves_the_rule_based_note(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9/v1")
    got = note()
    assert got["text"] is None and "did not give a usable answer" in got["source"] and len(got["lines"]) == 4


def test_the_note_says_when_the_must_pass_failure_is_there_today():
    # Only the match floor is shared, at the value Support has: its two must-pass failures are its own.
    plan = {"rights": TEAM, "versions": TEAM, "passage": TEAM, "words": TEAM, "floor": same("35")}
    assert "wrong in your own version too" in note("Support", plan)["lines"][3]["text"]
    assert "Your own version stays in place" in note("Contracts", PROPOSAL)["lines"][3]["text"]


@pytest.mark.parametrize("path", ["/nowhere", "/old/report.csv"])
def test_a_wrong_address_leads_to_the_page_and_is_not_cached(path):
    r = client.get(path, follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (307, "/")
    assert r.headers["cache-control"] == "private, no-store"
    assert client.get("/api/nowhere").status_code == 404


def test_the_guided_path_gives_the_numbers_in_the_readme():
    out = evaluate(PROPOSAL | {"versions": TEAM, "floor": TEAM})
    assert (out["headline"]["code"], team(out, "Contracts")["planRight"], out["replay"]["requests"]) == ("go", 11, 14)
    out = evaluate(PROPOSAL | {"versions": TEAM, "floor": TEAM, "words": TEAM})
    assert (out["headline"]["code"], team(out, "Support")["broken"], out["replay"]["requests"]) == ("go", 1, 2)
