from fastapi.testclient import TestClient

from callprep.api import app

client = TestClient(app)


def test_health_and_state():
    assert client.get("/health").json() == {"status": "ok"}
    state = client.get("/api/state").json()
    assert state["client"] == "Dana Whitlow" and state["counts"]["pairs"] == 12


def test_a_sentence_opens_with_the_two_turns_before_and_after():
    opened = client.get("/api/transcript/dana-2026-12-18", params={"turn": 10, "answer": "ad"}).json()
    assert [t["turn_no"] for t in opened["turns"]] == [8, 9, 10, 11]
    marked = [t for t in opened["turns"] if t["marked"]]
    assert marked[0]["text"] == "Yes. I'll place the ad by January fifteenth."


def test_another_clients_call_cannot_be_opened():
    assert client.get("/api/transcript/blake-2026-12-11", params={"turn": 2}).status_code == 404


def test_only_the_three_wordings_are_taken():
    assert client.post("/api/prepare", json={"answer": "I will"}).status_code == 422
    assert client.post("/api/prepare", json={"client": "blake"}).status_code == 422


def test_one_visitors_change_is_not_there_for_the_next():
    changed = client.post("/api/prepare", json={"answer": "ad", "next_batch": True}).json()
    again = client.post("/api/prepare", json={}).json()
    assert len(changed["promises"]) == 5 and len(again["promises"]) == 4
    assert again["covered_until"] == "Sunday 1:00 PM" and not again["batch_loaded"]


def test_every_proof_shown_is_the_words_of_its_turn():
    result = client.post("/api/prepare", json={}).json()
    for promise in result["promises"]:
        for proof in promise["proofs"]:
            opened = client.get(f"/api/transcript/{proof['call_id']}", params={"turn": proof["turn_no"]}).json()
            assert any(t["marked"] and proof["exact"] in t["text"] for t in opened["turns"])
