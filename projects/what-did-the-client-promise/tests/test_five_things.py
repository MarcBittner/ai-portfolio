from fastapi.testclient import TestClient

from callprep.api import app

client = TestClient(app)


def prepare(answer="heard", next_batch=False):
    response = client.post("/api/prepare", json={"answer": answer, "next_batch": next_batch})
    assert response.status_code == 200, response.text
    return response.json()


def find(result, word, section="promises"):
    found = [p for p in result[section] if word in p["what"].lower()]
    assert len(found) == 1, (word, [p["what"] for p in result[section]])
    return found[0]


def test_a_moved_promise_is_one_promise_with_its_history():
    calls = find(prepare(), "past client")
    assert calls["state"] == "open" and calls["moved"] and calls["due"] == "2027-01-08"
    assert [h["due"] for h in calls["history"]] == ["2026-12-18", "2027-01-08"]


def test_no_row_where_the_copy_covers_the_day_is_no_record():
    assert find(prepare(), "listing")["state"] == "no_record"


def test_no_row_where_the_copy_ends_earlier_is_still_syncing_until_the_batch_arrives():
    assert find(prepare(), "open house")["state"] == "syncing"
    assert find(prepare(next_batch=True), "open house")["state"] == "kept"
    assert find(prepare(), "open house")["state"] == "syncing"


def test_a_dropped_promise_shows_both_sentences():
    videos = find(prepare(), "video")
    assert videos["state"] == "dropped"
    assert len(videos["proofs"]) == 2


def test_a_real_sentence_the_client_only_nodded_to_is_left_out():
    result = prepare()
    assert not any("assistant" in p["what"].lower() for p in result["promises"])
    assert len(result["left_out"]) == 1
    left = result["left_out"][0]
    assert left["quote_stands"] and "I hear you" in left["reason"]


def test_accepting_the_ad_makes_a_promise_about_the_ad_resting_on_both_sentences():
    ad = find(prepare("ad"), " ad")
    assert ad["state"] == "open" and ad["due"] == "2027-01-15"
    assert [p["role"] for p in ad["proofs"]] == ["coach", "client"]


def test_somebody_elses_promise_stays_out():
    result = prepare("partner")
    assert not any(" ad" in p["what"].lower() or "assistant" in p["what"].lower() for p in result["promises"])
    assert any("somebody else" in left["reason"].lower() for left in result["left_out"])


def test_the_opening_sentence_starts_with_the_moved_one_and_never_with_the_syncing_one():
    opening = prepare()["opening"]
    assert "December 18" in opening and "January 8" in opening and "12" in opening
    assert "open house" not in opening.lower()
