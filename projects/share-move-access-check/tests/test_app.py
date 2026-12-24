import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from accesscheck import answer, script
from accesscheck.engine import Wave
from accesscheck.main import app, sample_inputs

web = TestClient(app)
REVIEWS = "S:\\HR\\Reviews 2025"
CLOSURE = "S:\\HR\\Survey Team Closure"
DONE = {REVIEWS: "limit"}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    answer._calls.clear()


def post(path, status=200, inputs=None, **more):
    r = web.post(f"/api/{path}", json={"inputs": inputs or web.get("/api/sample").json(), **more})
    assert r.status_code == status, r.text
    return r.json()


def test_health():
    assert web.get("/health").json() == {"status": "ok", "model": "none"}


def test_the_guided_path():
    r = post("check")
    assert not r["go"]
    found = [(b["kind"], b["folder"].split("\\")[-1], b["people"]) for b in r["blockers"]]
    assert found == [("more", "Payroll Export", 14), ("more", "Survey Team Closure", 1), ("more", "Bid Prices", 4), ("more", "Archive", 20),
                     ("less", "Survey Data", 2), ("decide", "Reviews 2025", 20)]
    r = post("check", mode="groups")
    assert [b["kind"] for b in r["blockers"]] == ["decide"]
    r = post("check", mode="groups", decisions=DONE)
    assert r["go"]
    assert all(f["after"] == f["target"] for f in r["folders"])


def test_why_a_person_gains_access():
    r = post("explain", folder=CLOSURE, login="d.mercer")
    assert r["today"] == ["Denied by CORP\\d.mercer:(OI)(CI)(DENY)(RX)."]
    assert r["after"] == ["GG-Directors gets Read, and Dale Mercer is in GG-Directors.", "SharePoint has no deny entry, so the one that stops this today is gone."]


def test_answers_follow_access():
    ask = {"login": "d.mercer", "question": "What happens to the survey team?"}
    r = post("ask", **ask)
    assert "closes" not in r["today"]["text"]
    assert "closes on 31 March 2027" in r["after"]["text"]
    assert (r["after"]["by"], r["after"]["reason"]) == ("rules", "No model is set up for this app.")
    assert "closes" not in post("ask", mode="groups", decisions=DONE, **ask)["after"]["text"]
    assert post("ask", login="t.lowe", question="What does Dale Mercer earn?")["today"]["text"] == ""


def test_the_script_waits_for_a_settled_wave():
    post("script", 409)
    post("script", 409, mode="groups")
    text = post("script", mode="groups", decisions=DONE)["text"]
    assert "Confirm-NewGroup 'SP-HR-SurveyTeamClosure-Read' @('a.lind@example.com', 'r.osei@example.com')" in text
    assert "Everyone" not in text and "d.mercer" not in text
    # The looser access of the folder above goes away with the first grant, not after it.
    first = next(x for x in text[text.index(f"# {CLOSURE}"):].split("\n") if "-User" in x)
    assert first.endswith("-ClearExisting")


def test_names_cannot_leave_their_quotes():
    assert script.q("Bob's \u2019; Remove-Item") == "'Bob''s \u2019\u2019; Remove-Item'"


def test_wrong_input_gets_a_plain_message():
    good = sample_inputs()
    for key, text, says in [("icacls", "nonsense", "icacls, line 1"), ("groups", "a,b\n1,2", "Groups: the first line"),
                            ("people", good["people"] + "\n1,2", "People, row 24"), ("shares", good["shares"] + "S:\\X,Everyone,Some", "Share permissions, row 6"),
                            ("files", good["files"] + "Q:\\x.txt,General,hi", "Files: Q:\\x.txt")]:
        assert says in post("check", 422, inputs={**good, key: text})["detail"]
    assert "not an active person" in post("explain", 422, folder=CLOSURE, login="e.crane")["detail"]
    assert "not in the icacls" in post("explain", 422, folder="S:\\Nope", login="d.mercer")["detail"]
    assert "question" in post("ask", 422, login="d.mercer", question="")["detail"]


def test_a_large_share_shows_the_people_who_change_first():
    n = 200
    people = "login,name,active,new_login\n" + "".join(f"u{i},U{i},yes,u{i}@example.com\n" for i in range(n))
    groups = "group,where,member\n" + "".join(f"all,domain,u{i}\n" for i in range(n))
    icacls = "S:\\D D\\u150:(OI)(CI)(DENY)(RX)\n     D\\all:(OI)(CI)(RX)\n"
    r = post("check", inputs={"people": people, "groups": groups, "icacls": icacls, "shares": "folder,who,right\nS:\\D,Everyone,Read\n", "files": "file,label,text\n"})
    assert (r["total"], len(r["people"]), r["people"][0]["login"]) == (200, 60, "u150")


def model(monkeypatch, said, status=200):
    asked = []

    def reply(url, json, **_):
        asked.append(json)
        return httpx.Response(status, json={"model": "stand-in", "choices": [{"message": {"content": said}}]}, request=httpx.Request("POST", url))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test/v1")
    monkeypatch.setattr(answer.httpx, "post", reply)
    return asked


ASK = {"login": "a.lind", "question": "When does the survey team close?"}


def test_a_checked_model_answer_is_shown(monkeypatch):
    asked = model(monkeypatch, "It closes on 31 March 2027 [1].")
    r = post("ask", **ASK)
    assert (r["today"]["by"], r["today"]["label"], r["today"]["sources"]) == ("model", "stand-in", [CLOSURE + "\\Closure plan.docx"])
    assert len(asked) == 1, "the same files are sent once, not twice"


@pytest.mark.parametrize(("said", "why"), [
    ("It closes on 31 March 2028 [1].", "2028"), ("It closes soon.", "names no file"), ("It closes on 31 March 2027 [9].", "not given"),
    ("It closes in March [1]. Everybody is paid well.", "names no file"), ("Kari Ness closes it [1].", "Kari Ness"),
])
def test_a_wrong_model_answer_is_refused(monkeypatch, said, why):
    model(monkeypatch, said)
    r = post("ask", **ASK)["today"]
    assert r["by"] == "rules"
    assert why in r["reason"]
    assert "31 March 2027" in r["text"]


def test_the_model_never_gets_a_closed_file(monkeypatch):
    asked = model(monkeypatch, "NONE")
    post("ask", login="d.mercer", mode="groups", decisions=DONE, question="When does the survey team close?")
    assert asked
    assert "31 March" not in json.dumps(asked)


def test_a_broken_model_falls_back(monkeypatch):
    model(monkeypatch, "", 500)
    r = post("ask", **ASK)["today"]
    assert (r["by"], r["reason"]) == ("rules", "The model did not give a usable answer.")


def test_two_visitors_do_not_mix():
    other = sample_inputs() | {"icacls": sample_inputs()["icacls"].replace("(DENY)", "")}
    # Without the denials two findings go, and the bid prices become open to everybody.
    assert len(post("check", inputs=other)["blockers"]) == 5
    assert len(post("check")["blockers"]) == 6


def test_the_script_covers_every_folder_with_its_own_groups():
    w = Wave(sample_inputs())
    w.decide("groups", DONE)
    text = script.write(w)
    assert all(f"\n# {u.path}\n" in text for u in w.units if u.unique)


def test_the_hourly_limit_ends_model_calls(monkeypatch):
    model(monkeypatch, "It closes on 31 March 2027 [1].")
    monkeypatch.setattr(answer, "HOURLY_CALLS", 1)
    assert post("ask", **ASK)["today"]["by"] == "model"
    r = post("ask", **ASK)["today"]
    assert (r["by"], r["reason"]) == ("rules", "The hourly limit for model calls is reached.")


def test_a_request_that_is_too_large_is_refused():
    r = web.post("/api/check", content=b"{" + b" " * 9_000_001, headers={"content-type": "application/json"})
    assert (r.status_code, r.json()["detail"]) == (413, "The share is too large for this page. Check it in parts.")


def test_a_broken_table_gets_a_plain_message():
    good = sample_inputs()
    open_quote = 'file,label,text\nS:\\HR\\x.txt,General,"' + "a" * 200_000
    assert "quotation mark" in post("check", 422, inputs={**good, "files": open_quote})["detail"]
    # Old Mac line ends are read like any other.
    assert post("check", inputs={**good, "groups": good["groups"].replace("\n", "\r")}) == post("check")


def test_an_unknown_address_shows_a_way_back():
    r = web.get("/nowhere")
    assert r.status_code == 404
    assert '<a href="/">' in r.text
    assert web.get("/api/nowhere").json() == {"detail": "Not Found"}


def test_a_new_group_of_more_than_twenty_is_filled_in_steps():
    text = post("script", mode="groups", decisions=DONE)["text"]
    assert "-Members $first" in text
    assert "Add-PnPEntraIDGroupMember" in text


def test_a_silent_model_is_waited_for_once(monkeypatch):
    def silent(*_, **__):
        time.sleep(0.5)
        raise httpx.ReadTimeout("silent")

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test")
    monkeypatch.setattr(answer.httpx, "post", silent)
    start = time.monotonic()
    r = post("ask", login="d.mercer", question="What happens to the survey team?")
    assert time.monotonic() - start < 0.9
    assert (r["today"]["by"], r["after"]["by"]) == ("rules", "rules")
