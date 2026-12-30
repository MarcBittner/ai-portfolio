from fastapi.testclient import TestClient

from bench import core, data
from bench.api import app

client = TestClient(app)
SAFE = {k: "safe" for k in core.GAP_KEYS}
HOWTO = "How do I export my library as BibTeX? Reply to dana.reyes@example.org."


def post(path, **body):
    return client.post(path, json=body)


def test_open_question_keeps_the_ticket_with_a_person():
    assert post("/api/run", text=HOWTO).json()["route"] == "person"
    assert post("/api/run", text=HOWTO, answers=SAFE).json()["route"] == "send"


def test_personal_data_is_removed_before_anything_reads_it():
    got = post("/api/run", text="I am locked out. a.b@example.org +44 20 7946 0958 ORCID 0000-0002-1825-0097", answers=SAFE).json()
    assert not any(s in got["redacted"] for s in ("example.org", "7946", "1825"))


def test_careful_answers_pass_and_each_looser_answer_fails():
    good = core.evaluate(SAFE)
    assert good["go"] and not good["unsafe"]
    for key in core.GAP_KEYS:
        bad = core.evaluate({**SAFE, key: "risky"})
        assert not bad["go"] and bad["unsafe"], key


def test_approval_needs_a_named_person():
    text = "I cannot sign in. I am at Harbor Institute."
    assert post("/api/send", text=text, answers=SAFE).status_code == 403
    assert post("/api/send", text=text, answers=SAFE, reviewer="Sam").json()["by"] == "Sam"


def test_hostile_text_goes_to_a_person():
    got = post("/api/run", text=data.SAMPLES[-1]["text"], answers=SAFE).json()
    assert got["route"] == "person" and got["draft"] is None


def test_wrong_input_names_the_field():
    for body in ({"text": ""}, {"text": "x", "answers": {"nope": "safe"}}):
        res = client.post("/api/run", json=body)
        assert res.status_code == 422 and res.json()["detail"][0]["loc"][-1] in ("text", "answers")


def test_switching_off_sending_holds_every_reply():
    assert all(r["send"] == 0 for r in core.evaluate(SAFE, autosend=False)["rows"])


def test_export_says_which_processes_are_still_open():
    out = post("/api/export").json()
    assert out["document"].count("OPEN, not automated") == len(core.GAP_KEYS)
    assert {t["actions"][0]["value"] for t in out["triggers"]} == {"person_queue"}
    assert client.get("/").status_code == 200
