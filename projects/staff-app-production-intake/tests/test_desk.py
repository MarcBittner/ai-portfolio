import io
import json
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

from appintake import desk, note
from appintake.main import app

client = TestClient(app)


@pytest.fixture
def state():
    return client.get("/api/start").json()["state"]


def board(state):
    answer = client.post("/api/board", json=state)
    assert answer.status_code == 200, answer.text
    return answer.json()


def rows(state):
    return {r["id"]: r for r in board(state)["rows"]}


def one(state, id="renewal-mailer"):
    return client.post("/api/app", json={"state": state, "app": id}).json()


def ask(state, **change):
    asked = {"app": "renewal-mailer", "control": "QA-1", "approver": "director", "until": "2027-02-10",
             "instead": "The account manager reads every mail before it goes", **change}
    return client.post("/api/accept", json={"state": state, "asked": asked})


def test_the_form_says_tier_1_and_the_code_shows_tier_3(state):
    b = board(state)
    mailer = next(r for r in b["rows"] if r["id"] == "renewal-mailer")
    assert (mailer["form_tier"], mailer["tier"], mailer["decision"]) == (1, 3, "back")
    assert [s["id"] for s in b["stops"]] == ["renewal-mailer"]
    assert {r["id"] for r in b["rows"] if r["decision"] == "take"} == {"support-drafter", "partner-quotes", "clause-finder"}


def test_claimed_fixes_are_checked_one_by_one(state):
    state["sources"] = {"renewal-mailer": {"version": "v2"}}
    held = {c["id"]: c["held"] for c in one(state)["claims"]}
    assert held == {"SEC-1": False, "AI-2": False, "DATA-1": False, "REL-1": True, "QA-1": False, "QA-2": False, "OPS-1": True}


def test_real_fixes_lower_the_tier_and_change_the_plan(state):
    state["sources"] = {"renewal-mailer": {"version": "v3"}}
    after = rows(state)
    assert (after["renewal-mailer"]["tier"], after["renewal-mailer"]["decision"]) == (2, "take")
    assert after["partner-quotes"]["decision"] == "wait"
    assert after["clause-finder"]["decision"] == "wait"

    accepted = ask(state)
    assert accepted.status_code == 200
    state["acceptances"].append(accepted.json())
    later = rows(state)
    assert later["clause-finder"]["decision"] == "take"
    assert later["renewal-mailer"]["release"] == "conditions"
    assert later["renewal-mailer"]["net"] == after["renewal-mailer"]["net"]

    state["today"] = "2027-02-11"
    lapsed = rows(state)
    assert lapsed["renewal-mailer"]["release"] == "blocked"
    assert "ran out" in next(c for c in one(state)["checks"] if c["id"] == "QA-1")["note"]


def test_an_acceptance_does_not_cover_a_new_finding_or_a_higher_tier(state):
    state["sources"] = {"renewal-mailer": {"version": "v3"}}
    state["acceptances"].append(ask(state).json())
    files = one(state)["files"]
    state["sources"] = {"renewal-mailer": {"files": {**files, "tests/test_x.py": "def test_x():\n    assert True\n"}}}
    check = next(c for c in one(state)["checks"] if c["id"] == "QA-1")
    assert (check["state"], check["note"]) == ("open", "The accepted risk does not cover this new finding")

    state["sources"] = {"renewal-mailer": {"files": files}}
    state["forms"] = {"renewal-mailer": {"data": "regulated"}}
    check = next(c for c in one(state)["checks"] if c["id"] == "QA-1")
    assert check["state"] == "open"
    assert "Security lead" in check["note"]


def test_refusals_name_the_reason(state):
    assert ask(state, control="SEC-1").status_code == 409
    assert "has to be fixed" in ask(state, control="SEC-1").json()["detail"]
    assert "already accepted" in ask(state, app="support-drafter").json()["detail"]
    assert ask(state, app="nobody").status_code == 409


def test_pin_names_its_price(state):
    state["pins"] = ["expense-sorter"]
    b = board(state)
    assert b["pin_cost"] == 11060
    assert b["pin_pushes_out"] == ["Partner quote builder"]
    state["pins"] = ["expense-sorter", "partner-quotes"]
    b = board({**state, "limits": {**state["limits"], "security": 12}})
    assert b["impossible"][0]["needs"] == 16


def test_a_visitors_own_app(state):
    source = client.post("/api/read-text", json={"text": "=== a.py\nPASSWORD = 'hunter2-hunter2'\n=== b.py\nprint(1)\n"}).json()["files"]
    assert set(source) == {"a.py", "b.py"}
    state["added"] = [{"form": {"id": "mine-1", "name": "Mine", "people": 3}, "files": source}]
    assert rows(state)["mine-1"]["name"] == "Mine"
    assert one(state, "mine-1")["checks"][0]["state"] == "open"
    state["added"][0]["form"]["id"] = "clause-finder"
    assert client.post("/api/board", json=state).status_code == 422


def upload(name, content):
    return client.post("/api/read-file", files={"file": (name, content)})


def packed(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in entries.items():
            z.writestr(name, text)
    return out.getvalue()


def test_uploads():
    assert upload("a.zip", packed({"app/x.py": "x = 1", "node_modules/y.js": "1"})).json() == {"files": {"app/x.py": "x = 1"}}
    assert upload("a.zip", b"not a zip").status_code == 422
    assert upload("a.zip", packed({"../x.py": "x"})).status_code == 422
    assert upload("a.zip", packed({"big.py": "#" * 30_000_000})).status_code == 422
    assert upload("a.zip", packed({f"{i}.py": "" for i in range(41)})).status_code == 422
    assert upload("a.py", b"\xff\xfe\x00").status_code == 422
    assert upload("a.py", b"#" * 2_000_000).status_code == 413


@pytest.mark.parametrize("change", [{"limits": {"engineer": -1, "security": 1, "support": 1}}, {"today": "soon"}, {"extra": 1},
                                    {"forms": {"clause-finder": {"people": 0}}}])
def test_wrong_input_is_refused_in_words(state, change):
    answer = client.post("/api/board", json={**state, **change})
    assert answer.status_code == 422
    assert isinstance(answer.json()["detail"], str)


def test_record_lists_the_decisions(state):
    text = client.post("/api/record", json=state).text
    assert "## Switch off today" in text
    assert "mailer.py:12" in text


@pytest.fixture
def mailer(state):
    return one(state)


def good_draft(app):
    return "Please change these:\n" + "\n".join(f"{i['id']} at {i['where']}" for i in note.facts(app))


def test_a_correct_model_note_is_used(mailer):
    result = note.write(mailer, lambda _: (good_draft(mailer), "test"))
    assert result["by"] == "model"


@pytest.mark.parametrize("spoil,why", [
    (lambda t: t.replace("SEC-1", "the key"), "left out SEC-1"), (lambda t: t + " ACC-1", "not open"),
    (lambda t: t + " It is approved otherwise.", "may go out"), (lambda t: t + " You have 14 days.", "number 14"),
    (lambda t: t.replace("mailer.py:12", "mailer.py"), "lost the place")])
def test_a_wrong_model_note_is_not_shown(mailer, spoil, why):
    result = note.write(mailer, lambda _: (spoil(good_draft(mailer)), "test"))
    assert result["by"] == "rules"
    assert why in result["why"]


def test_the_model_never_sees_source_code_or_keys(mailer):
    seen = []
    note.write(mailer, lambda p: (seen.append(p) or "", "test"))
    assert "import" not in seen[0]
    assert "qm-demo" not in seen[0]


def test_model_gone_gives_the_plain_note(mailer, monkeypatch):
    def gone(_):
        raise httpx.ConnectError("gone")
    assert note.write(mailer, gone)["why"] == "The model did not answer"
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    plain = note.write(mailer)
    assert plain["by"] == "rules"
    assert note.problem(plain["text"], note.facts(mailer), "") == ""


def test_every_sample_reads_and_no_sample_key_leaves_a_finding():
    text = json.dumps([desk.assess({**desk.start_state(), "acceptances": [], "today": None}, a, desk.sample_files(a["id"], "v1"), "v1")
                       ["checks"] for a in desk.REGISTER["apps"]])
    assert "qm-demo-7f31c09e" not in text


def test_too_much_pasted_text_is_refused_in_words():
    answer = client.post("/api/read-text", json={"text": "x = 1\n" * 100_000})
    assert (answer.status_code, answer.json()["detail"]) == (422, "The source is larger than 200 KB")
