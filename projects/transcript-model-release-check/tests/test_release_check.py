from fastapi.testclient import TestClient

from releasecheck.api import app

client = TestClient(app)


def check(candidate, **limits):
    return client.post("/api/check", json={"candidate": candidate, **limits}).json()


def test_a_better_average_is_held_when_telephone_audio_loses_a_not():
    result = check("candidate1")
    assert result["overall"]["new"]["wer"] < result["overall"]["current"]["wer"]
    assert result["verdict"] == "hold"
    phone = next(g for g in result["groups"] if g["name"] == "Telephone")
    assert phone["new"]["wer"] > phone["current"]["wer"] and phone["new"]["meaning"] == 3


def test_the_retrained_candidate_ships():
    assert check("candidate2")["verdict"] == "ship"


def test_a_new_meaning_error_holds_even_when_every_word_limit_is_wide_open():
    result = check("candidate1", max_wer_rise=100)
    assert result["reasons"] == ["3 segment(s) have a new error that changes the meaning."]


def test_your_own_lines_and_a_wrong_line_count():
    said = "Judge: You may not leave the state."
    body = {"reference": said, "current": said, "new": "Witness: You may leave the state."}
    result = client.post("/api/own", json=body).json()
    assert result["overall"]["new"] == {"segments": 1, "words": 6, "wer": 16.7, "speaker_error": 100.0, "meaning": 1}
    wrong = client.post("/api/own", json={**body, "new": said + "\n" + said})
    assert wrong.status_code == 422 and wrong.json()["detail"].startswith("new: ")


def test_training_rows_are_screened_masked_and_split_by_hearing():
    d = client.get("/api/training").json()
    reasons = {r["audio"]: r["dropped"] for r in d["rows"] if r["dropped"]}
    assert reasons == {
        "clip-004.wav": "duplicate",
        "clip-005.wav": "no text",
        "clip-006.wav": "marked inaudible",
        "clip-007.wav": "longer than the 30 second window",
        "clip-008.wav": "words and audio length do not fit",
        "clip-009.wav": "same words as a test segment",
    }
    assert "204 551" not in d["jsonl"] and "014-2290" not in d["jsonl"] and d["redacted"] == 2
    sides = {}
    for r in d["rows"]:
        if r["split"]:
            sides.setdefault(r["hearing"], set()).add(r["split"])
    assert all(len(s) == 1 for s in sides.values()) and d["train"] and d["validation"]
