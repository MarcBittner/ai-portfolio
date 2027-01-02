import pytest
from fastapi.testclient import TestClient

from clipcheck.api import app, limiter
from clipcheck.count import run_count

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_limit():
    limiter.reset()


def check(start, end, talk="long"):
    return client.post("/api/check", json={"talk": talk, "start": start, "end": end})


def test_health():
    assert client.get("/health").status_code == 200


def test_first_clip_is_on_the_page_before_any_press():
    page = client.get("/").text
    assert "Does this short clip still say what the founder said?" in page
    assert "We bought that building for four million and sold it for eleven." in page


def test_six_clips_three_fair_three_held_and_moving_one_end_mends_it():
    result = client.post("/api/run").json()
    assert len(result["cards"]) == 6
    first = result["cards"][0]
    assert first["status"] == "held"
    assert [c["status"] for c in result["cards"]] == ["held", "fair"] * 3
    third = result["cards"][2]
    assert check(third["start"], third["shortest"]["end"]).json()["status"] == "fair"


def test_check_names_the_missing_sentence_and_the_shortest_cut():
    body = check(17, 17).json()
    assert body["status"] == "held"
    assert body["missing"][0]["n"] == 18
    assert body["missing"][0]["at"] == "1:21"
    assert body["shortest"]["start"] <= 17 <= 18 <= body["shortest"]["end"]


def test_long_shortest_cut_offers_two_pieces():
    body = check(36, 36).json()
    assert body["shortest"]["seconds"] > 60
    assert len(body["shortest"]["pieces"]) >= 2
    # The long stretch holds a promise of returns; the two pieces do not.
    assert body["shortest"]["needs_person"] is False


@pytest.mark.parametrize("payload", [
    {"talk": "long", "start": 5, "end": 4},
    {"talk": "nope", "start": 1, "end": 2},
    {"talk": "long", "start": 0, "end": 2},
    {"talk": "long", "start": 1, "end": 9999},
    {"talk": "long", "start": "1", "end": 2},
    {"talk": "long", "start": 1},
])
def test_wrong_input_is_422_with_a_reason(payload):
    reply = client.post("/api/check", json=payload)
    assert reply.status_code == 422
    assert isinstance(reply.json()["detail"], str) and reply.json()["detail"]


def test_a_held_clip_gives_no_download():
    for kind in ("captions.vtt", "cut.json"):
        reply = client.get(f"/api/download/{kind}", params={"talk": "long", "start": 17, "end": 17})
        assert reply.status_code == 409
        assert "lender" in reply.json()["detail"]
    assert client.get("/api/download/cut.json", params={"talk": "long", "start": 114, "end": 116}).status_code == 409


def test_a_fair_clip_downloads_captions_and_cut_list():
    params = {"talk": "long", "start": 15, "end": 19}
    vtt = client.get("/api/download/captions.vtt", params=params)
    assert vtt.status_code == 200 and vtt.text.startswith("WEBVTT\n")
    assert "00:00:00.000 -->" in vtt.text and "<00:00:0" in vtt.text
    cut = client.get("/api/download/cut.json", params=params).json()
    assert cut["end_seconds"] > cut["start_seconds"]


def test_too_large_a_body_and_too_many_calls_are_turned_away():
    assert client.post("/api/check", content=b"x" * 5000).status_code == 413
    limiter.reset()
    codes = [check(1, 2).status_code for _ in range(limiter.limit + 1)]
    assert codes[-1] == 429


def test_the_count_on_the_page_is_the_count_of_the_run():
    shown = client.post("/api/run").json()["count"]
    ran = run_count()
    assert shown == ran
    assert ran["cuts"] == 72 and ran["unfair"] == 36 and ran["fair"] == 36
    assert ran["tool"]["let_through"] == sum(1 for w in ran["tool"]["wrong"] if not w["fair"])


def test_a_caption_falls_when_the_visitor_cuts_its_numbers_away():
    body = client.post("/api/check", json={"talk": "long", "start": 18, "end": 18, "clip": 1}).json()
    assert not any(k["ok"] for k in body["captions"] if "four" in k["text"])


def test_a_bad_download_address_says_why_in_words():
    reply = client.get("/api/download/cut.json", params={"talk": "long", "start": "a", "end": 2})
    assert reply.status_code == 422 and isinstance(reply.json()["detail"], str)


def test_no_sentence_numbers_in_the_list_of_wrong_ones():
    assert all(w["at"] and "start" not in w for w in run_count()["tool"]["wrong"])
