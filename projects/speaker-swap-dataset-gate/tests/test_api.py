import json
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from swapgate import note, samples
from swapgate.main import app

web = TestClient(app)
ALL = {s: "repair" for s in ("S-202", "S-203", "S-204", "S-205", "S-207", "S-208")}


def evaluate(**state):
    r = web.post("/api/evaluate", json=state)
    assert r.status_code == 200, r.text
    return r.json()


def answers(view, only=lambda q: True):
    return {q["row"]: q["key"] for q in view["queue"] if only(q)}


def test_the_usual_checks_pass_while_six_sessions_are_wrong():
    view = evaluate()
    assert [c["bad"] for c in view["checks"]] == [0] * 8
    assert [s["id"] for s in view["sessions"] if s["problems"]] == sorted(ALL)


def test_the_guided_path_refused_then_answered_then_cut():
    r = web.post("/api/cut", json={})
    assert r.status_code == 409 and r.json()["blockers"][0]["kind"] == "speakers"
    r = web.post("/api/cut", json=dict(decisions=ALL))
    assert r.status_code == 409 and [b["code"] for b in r.json()["blockers"]] == ["ideation", "risk_question"]
    view = evaluate(decisions=ALL)
    first = answers(view, lambda q: q["session"] == "S-202")
    r = web.post("/api/cut", json=dict(decisions=ALL, answers=first))
    assert r.status_code == 200, r.text
    v = r.json()["version"]
    assert v["test_changed"] == ["S-208"] and v["held"]
    assert next(x for x in v["rows"] if x["row"] == "S-202:9")["speaker"] == "clinician"


def test_the_sample_key_gives_every_row_its_true_speaker_and_code():
    settled = {"S-203": "A", "S-204": "labels"}
    view = evaluate(decisions=ALL, settled=settled)
    done = evaluate(decisions=ALL, settled=settled, answers=answers(view))
    assert done["queue"] == [] and done["blockers"] == []
    for s in samples.SESSIONS:
        for i, t in enumerate(s["turns"], 1):
            if t["truth"] in ("clinician", "participant"):
                got = done["states"][f"{s['id']}:{i}"]
                assert (got["state"], got["speaker"], got["code"]) == ("in", t["truth"], t["truth_code"])


def test_a_planted_swap_is_counted_against_the_truth():
    p = evaluate(plant=dict(session="S-206", first=4, last=8))["planted"]
    assert (p["wrong"], p["found"], p["missed"], p["false"]) == (5, 5, 0, 0)
    assert web.post("/api/evaluate", json=dict(plant=dict(session="S-206", first=4, last=40))).status_code == 422
    assert web.post("/api/evaluate", json=dict(plant=dict(session="S-999", first=1, last=2))).status_code == 422


def test_a_turn_too_short_to_measure_is_named_as_such_on_the_page_and_in_the_version(cut):
    view = evaluate(plant=dict(session="S-210", first=12, last=12))
    assert view["planted"]["missed"] == view["planted"]["short"] == 1
    turns = next(s for s in view["sessions"] if s["id"] == "S-210")["turns"]
    assert [t["n"] for t in turns if t["taken"]] == [12]
    assert "S-210:12" in cut[1]["version"]["unmeasured"]


def test_two_visitors_do_not_see_each_other():
    evaluate(decisions=ALL)
    assert evaluate()["queue"] == []


def test_a_code_for_the_other_person_is_refused_in_words():
    wrong = {"S-202:9": dict(role="clinician", code="ideation")}
    r = web.post("/api/evaluate", json=dict(decisions=ALL, answers=wrong))
    assert r.status_code == 422 and "is a code for the participant" in r.json()["error"]


def test_a_recording_is_private_and_not_stored():
    r = web.get("/api/recording/S-202")
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
    assert web.get("/api/recording/S-999").status_code == 404


def table(sid, start="start", end="end", scale=1, names=("clinician", "participant")):
    lines = [f"{start},{end},speaker,text,code"]
    for t in samples.BY_ID[sid]["turns"]:
        who = names[t["speaker"] == "participant"]
        lines.append(f"{t['start'] * scale:.2f},{t['end'] * scale:.2f},{who},\"{t['text']}\",{t['code'] or ''}")
    return "\n".join(lines)


def test_an_own_transcript_with_other_column_names_and_milliseconds():
    sound = web.get("/api/recording/S-202").content
    text = table("S-202", "start_ms", "end_ms", 1000, ("Therapist", "Client"))
    r = web.post("/api/check", data=dict(transcript=text),
                 files=dict(recording=("a.wav", sound, "audio/wav")))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["session"]["problems"] == ["swap"]
    assert "Read the times as milliseconds." in d["said"] and "Read speaker “therapist” as clinician." in d["said"]
    assert d["corrected"][8]["speaker"] == "clinician" and d["corrected"][8]["state"] == "held"


@pytest.mark.parametrize("text,says", [
    ("", "transcript"), ("start,end,speaker,text", "no turns"), ("[1,2]", "list of turns"), ("{oops", "not valid JSON"),
    ("a,b\n1,2", "No column for start"), ("start,end,speaker,text\n0,1,SPEAKER_00,hi", "is not known here"),
    ("start,end,speaker,text\n0,x,client,hi", "is not a time"),
    ("start,end,speaker,text\n5,4,client,hi", "ends at 4.00"),
    ("start,end,speaker,text\n0,1,rater,hi\n1,100,client,yes", "recording is"),
    ("start,end,speaker,text\n0,1,client,hi, there", "quotes"),
    ("start,end,speaker,text\n0,1,client,hi", "same speaker"), ("[" * 100_000, "not valid JSON"),
    ("start,end,speaker,text,code\n0,1,client,hi,joy", "not in the scheme")])
def test_a_broken_transcript_is_refused_in_words(text, says):
    r = web.post("/api/check", data=dict(transcript=text, sample="S-201"))
    assert r.status_code == 422 and says in r.json()["error"], r.text


def test_a_transcript_that_is_far_too_long_is_refused_in_words():
    r = web.post("/api/check", data=dict(transcript="x" * 400_001, sample="S-201"))
    assert r.status_code == 422 and r.json()["error"].startswith("The transcript is longer than 400,000 characters")


@pytest.mark.parametrize("path", ["/nope", "/robots.txt", "/rows.csv"])
def test_an_unknown_address_leads_back_to_the_page(path):
    r = web.get(path)
    assert r.status_code == 404 and 'href="/"' in r.text


def test_no_address_of_the_server_ends_like_a_file_that_would_be_kept_for_everybody():
    paths = [r.path for r in app.routes if hasattr(r, "path")]
    assert not [p for p in paths if re.search(r"\.(csv|xlsx|pdf|zip|png)$", p)]


def test_too_much_sound_is_refused():
    big = dict(recording=("a.wav", bytes(6_100_000), "audio/wav"))
    r = web.post("/api/check", data=dict(transcript="x"), files=big)
    assert r.status_code == 413


@pytest.fixture
def cut():
    view = evaluate(decisions=ALL)
    state = dict(decisions=ALL, answers=answers(view, lambda q: q["session"] == "S-202"))
    return state, web.post("/api/cut", json=state).json()


def test_without_a_model_rules_write_the_note(cut, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = web.post("/api/note", json=cut[0]).json()
    assert d["by"] == "rules" and "No language model" in d["why"] and "S-208" in d["text"]
    assert note.problem(d["text"], note.facts(cut[1])) == ""


def test_the_note_counts_one_in_the_singular(cut):
    text = note.plain(note.facts(cut[1]))
    assert "1 of the old ones was on" in text
    one = dict(note.facts(cut[1]), rows_left_out=1, rows_held_back=1)
    assert "1 row is held back" in note.plain(one) and "1 row is left out" in note.plain(one)


def test_with_a_dead_address_rules_write_the_note(cut, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    d = web.post("/api/note", json=cut[0]).json()
    assert d["by"] == "rules" and "did not answer" in d["why"]


def test_the_model_sees_counts_and_no_words_of_a_session(cut):
    seen = []
    note.write(cut[1], ask=lambda f: seen.append(json.dumps(f)) or "")
    for s in samples.SESSIONS:
        for t in s["turns"]:
            for sentence in re.findall(r"[^.?!]{12,}", t["text"]):
                assert sentence not in seen[0]


def test_a_model_note_is_checked_before_it_is_shown(cut):
    good = note.plain(note.facts(cut[1]))
    assert note.write(cut[1], ask=lambda f: good)["by"] == "model"
    for bad, why in ((good + " Recall rose by 9731 points.", "9731"), (good.replace("S-208", "one session"), "S-208"),
                     (good.replace("held back", "gone"), "held back"), (good + " That is most, 4 %.", "percentage")):
        d = note.write(cut[1], ask=lambda f, bad=bad: bad)
        assert d["by"] == "rules" and why in d["why"]

    def down(f):
        raise httpx.ConnectError("no")
    assert note.write(cut[1], ask=down)["by"] == "rules"


def test_the_page_and_health():
    assert web.get("/health").json() == {"ok": True}
    assert web.get("/").status_code == 200
    assert web.get("/app.js").status_code == 200 and web.get("/style.css").status_code == 200
