import http.client
import json

import pytest
from fastapi.testclient import TestClient

from modelswitch import board, note, rules, sample
from modelswitch.main import app

client = TestClient(app)
NOTES_HOME, NOTES_HOSPICE = f"{sample.NOTES}|Home health", f"{sample.NOTES}|Hospice"
CALLS_HOME = f"{sample.CALLS}|Home health"
HEADER = "task,group,case,live_judge,new_judge,live_nurse,new_nurse,live_seconds,new_seconds,live_cost,new_cost\n"


def post(path="/api/board", **state):
    r = client.post(path, json=state)
    assert r.status_code == 200, r.text
    return r.json()


def calls(b):
    return {g["id"]: g["call"] for g in b["groups"]}


def table(n, reads=0, task="T", group="G", nurse="ok"):
    return HEADER + "".join(f"{task},{group},c{i},ok,ok,{'ok' if i < reads else ''},{nurse if i < reads else ''},1,1,0.1,0.01\n"
                            for i in range(n))


def test_first_screen():
    b = post()
    assert b["summary"]["calls"] == {"switch": 1, "read": 3, "keep": 4, "person": 1}
    blockers = {g["group"] + g["task"][:3]: g["blocker"] for g in b["groups"] if g["call"] == "keep"}
    assert sorted(blockers.values()) == ["money", "quality", "safety", "safety"]
    assert [p["id"] for p in b["plan"]["picks"]] == [NOTES_HOME, NOTES_HOSPICE]
    assert b["plan"]["even"]["closed"] == 0


def test_this_weeks_reads_clear_one_group_and_stop_another():
    picks = post()["plan"]["picks"]
    after = post(reads={p["id"]: p["reads"] for p in picks})
    assert calls(after)[NOTES_HOME] == "switch"
    hospice = next(g for g in after["groups"] if g["id"] == NOTES_HOSPICE)
    assert (hospice["call"], hospice["blocker"], hospice["new"]["critical"]) == ("keep", "safety", 3)
    errors = client.post("/api/cases", params={"group": NOTES_HOSPICE}, json={"reads": {NOTES_HOSPICE: 59}}).json()["errors"]
    assert len(errors) == 3 and all(e["new_judge"] == "ok" and e["new_nurse"] == "critical" for e in errors)
    # the next week goes to the group that had to wait
    assert [p["id"] for p in after["plan"]["picks"]] == [CALLS_HOME]


def test_one_more_nurse_hour_lets_a_third_group_in():
    s = post()["settings"]
    assert len(post(settings=s | {"hours": 21})["plan"]["picks"]) == 3


def test_sample_texts_say_what_the_verdicts_say():
    cells, sealed = sample.load()
    ids = [c.id for cs in cells.values() for c in cs]
    assert len(ids) == len(set(ids))
    for key, cases in cells.items():
        for c in cases:
            live, new = (c.live_nurse, c.new_nurse) if c.read else sealed[c.id]
            if key.startswith(sample.CALLS):
                if new == "critical":
                    assert c.new_output == sample.QUEUES[2] and c.live_output != c.new_output or live == "critical"
                if live == new == "ok":
                    assert c.live_output == c.new_output
            elif live == new == "ok":
                assert c.live_output == c.new_output
            elif new != "ok" and live == "ok":
                assert c.new_output != c.live_output
        # the judge's flags have all been read, and come first
        assert all(c.read for c in cases if c.flagged)


def test_a_nurse_mark_can_reverse_a_switch():
    key = f"{sample.MEDS}|Home health, typed notes"
    assert calls(post())[key] == "switch"
    unread = client.post("/api/cases", params={"group": key}, json={}).json()["next"][0]["id"]
    assert calls(post(marks={key: {unread: ["ok", "critical"]}}))[key] == "read"
    assert client.post("/api/board", json={"marks": {key: {unread: ["ok", "bad"]}}}).status_code == 422


def test_own_table():
    b = post(csv=table(200, 149))
    assert b["own"] and calls(b) == {"T|G": "switch"}
    b = post(csv=table(200, 100))
    assert calls(b) == {"T|G": "read"} and b["plan"]["picks"][0]["reads"] == 49
    assert b["plan"]["picks"][0]["cases"][0] == "c100"
    # nothing is sealed for a pasted table: asking for reads changes nothing
    assert post(csv=table(200, 100), reads={"T|G": 49})["groups"][0]["short"] == 49


def test_format_example_is_accepted():
    b = post(csv=client.get("/api/format").text)
    assert len(b["groups"]) == 2


@pytest.mark.parametrize("text,says", [
    ("", "Missing: task"),
    ("hello", "Missing: task"),
    (HEADER, "no case below"),
    (HEADER + "T,G,c1,ok,fine,,,1,1,1,1", 'Row 2: new_judge is "fine"'),
    (HEADER + "T,G,c1,ok,ok,ok,,1,1,1,1", "only one verdict"),
    (HEADER + "T,G,c1,ok,ok,,,1,x,1,1", 'new_seconds is "x"'),
    (HEADER + "T,G,c1,ok,ok,,,1,nan,1,1", "expected a number"),
    (HEADER + "T,G,c1,ok,ok,,,-1,1,1,1", "expected a number"),
    (HEADER + "T,G,c1,ok,ok", "live_seconds"),
    (HEADER + "T,,c1,ok,ok,,,1,1,1,1", "group is empty"),
    (table(3) + "T,G,c1,ok,ok,,,1,1,1,1", "Row 5: case c1 is in this group twice"),
    (table(5001), "The most this page takes"),
    (HEADER + "".join(f"T,G{i},c,ok,ok,,,1,1,1,1\n" for i in range(31)), "31 patient groups"),
])
def test_bad_tables_say_what_to_fix(text, says):
    r = client.post("/api/board", json={"csv": text})
    assert r.status_code == 422 and says in r.json()["detail"]


def test_bad_settings_and_groups():
    s = post()["settings"]
    r = client.post("/api/board", json={"settings": s | {"hours": -1}})
    assert r.status_code == 422 and r.json()["detail"] == "Nurse hours: must be greater than or equal to 0. Nothing was changed."
    assert client.post("/api/cases", params={"group": "x"}, json={}).status_code == 404
    assert client.post("/api/board", content=b"x" * 4_000_001).status_code == 413


def test_visitors_do_not_see_each_other():
    post(reads={NOTES_HOME: 39})
    assert calls(post())[NOTES_HOME] == "read"


def answer(b, **change):
    groups = [{"id": f["id"], "call": f["call"], "why": f["facts"]} for f in note.facts(b)]
    groups[0] |= change
    return {"opening": "Here are the calls.", "groups": groups}


def test_model_note_is_shown_only_when_it_keeps_the_calls_and_figures():
    b = board.build(board.State())
    good = note.write(b, chat=lambda *a: ("```json\n" + json.dumps(answer(b)) + "\n```", "m"))
    assert good["source"] == "model" and "Switch to the new model" in good["text"]
    for bad, says in [
        (answer(b, call="keep"), "changed the call"),
        (answer(b, why="Only 7 errors were found."), "figure"),
        (answer(b, why="Only seven errors were found."), "figure"),
        (answer(b, why="This model is safe."), "promised"),
        (answer(b, id="G77"), "left out or invented"),
        ({"opening": "x", "groups": []}, "left out or invented"),
        (answer(b) | {"opening": "We save 40 percent."}, "opening"),
        (["no"], "form"),
        ({"opening": "x", "groups": [1]}, "form"),
    ]:
        out = note.write(b, chat=lambda *a, bad=bad: (json.dumps(bad), "m"))
        assert out["source"] == "rules" and says in out["label"], (bad, out["label"])


@pytest.mark.parametrize("reply", ["", "no json", "{", None, 5])
def test_model_nonsense_falls_back(reply):
    b = board.build(board.State())
    assert note.write(b, chat=lambda *a: (reply, "m"))["source"] == "rules"


def test_note_without_and_with_a_dead_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = post("/api/note")
    assert out["source"] == "rules" and "no model is connected" in out["label"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert "did not answer" in post("/api/note")["label"]


def test_rule_note_passes_its_own_check():
    b = board.build(board.State())
    given = note.facts(b)
    assert note.problem(answer(b), given) == ""


def test_summary_counts_by_hand():
    b = post()
    s = b["summary"]
    assert s["route"]["net"] == pytest.approx(b["groups"][0]["money"]["net"])
    assert s["person_hours"] == pytest.approx(1900 * 6 / 60)
    cells, cfg = board.resolve(board.State())
    hospice = cells[f"{sample.MEDS}|Hospice"]
    # 2 flagged and confirmed; 2 more among the 127 unflagged reads, spread over 397 unflagged cases
    assert rules.assess(f"{sample.MEDS}|Hospice", hospice, cfg)["new"]["estimate"] == pytest.approx((2 + 397 * 2 / 127) / 400)


def test_a_case_marked_by_hand_is_not_counted_again_in_the_weeks_reads():
    first = client.post("/api/cases", params={"group": NOTES_HOME}, json={}).json()["next"][0]["id"]
    marks = {NOTES_HOME: {first: ["ok", "ok"]}}
    pick = post(marks=marks)["plan"]["picks"][0]
    assert (pick["id"], pick["reads"]) == (NOTES_HOME, 38)
    group = next(g for g in post(marks=marks, reads={NOTES_HOME: 38})["groups"] if g["id"] == NOTES_HOME)
    assert (group["call"], group["short"]) == ("switch", 0)


def test_summary_says_how_many_errors_the_reads_cannot_rule_out():
    # one group, 149 clean reads of 200, 10,000 cases a month: none found, but 1 - 0.05^(1/149) = 1.99% is still possible
    s = post(csv=table(200, 149))["summary"]
    assert s["route"]["critical"] == 0
    assert s["route"]["worst"] == pytest.approx(10_000 * (1 - 0.05 ** (1 / 149)), abs=0.1)
    assert s["everywhere"]["worst"] == s["route"]["worst"]


def test_a_clean_but_small_test_set_is_not_blamed_on_the_model():
    g = post(csv=table(70, 60))["groups"][0]
    assert g["blocker"] == "safety" and "too few" in g["reason"] and "Fix the model" not in g["reason"]


def test_a_dearer_model_is_not_said_to_cut_the_bill():
    g = post(csv=table(200, 149).replace(",0.1,0.01", ",0.1,0.2"))["groups"][0]
    assert g["blocker"] == "money" and "rises by $1,000" in g["reason"]


def test_format_example_shows_two_different_calls():
    assert sorted(calls(post(csv=client.get("/api/format").text)).values()) == ["keep", "read"]


def test_a_broken_answer_from_the_model_falls_back():
    def cut(*_):
        raise http.client.IncompleteRead(b"{")

    assert note.write(board.build(board.State()), chat=cut)["source"] == "rules"


def test_an_unreadable_table_gets_a_plain_sentence():
    r = client.post("/api/board", json={"csv": HEADER + '"' + "a" * 200_000})
    assert r.status_code == 422 and "quotation mark" in r.json()["detail"]


def test_no_cases_a_month_means_no_gain():
    s = post(csv=table(200, 149))["settings"] | {"volumes": {"T|G": 0}}
    g = post(csv=table(200, 149), settings=s)["groups"][0]
    assert g["reason"] == "The model bill does not fall, so there is nothing to gain."
