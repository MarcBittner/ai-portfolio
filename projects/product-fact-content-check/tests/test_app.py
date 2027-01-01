from fastapi.testclient import TestClient

from factcheck.app import app


def test_the_guided_path_and_the_reset():
    a, b = TestClient(app), TestClient(app)
    assert a.get("/health").status_code == 200
    first = a.get("/api/state").json()
    assert first["checked"] is None and len(first["pieces"]) == 12
    assert a.post("/api/approve").status_code == 409

    today = a.post("/api/check", json={"sheet": "today"}).json()
    assert today["summary"]["main"] == "7 can go on the shop page, 5 are held"
    assert [p["result"]["verdict"] for p in today["pieces"]][:5] == ["held"] * 5
    assert a.post("/api/approve").json()["approved"] == 7

    changed = a.post("/api/check", json={"sheet": "black_legs"}).json()
    assert changed["summary"]["change"] == (
        "Before: 7 could go out. Now: 3. Five approved pieces must come down, one held piece is right now.")
    # the fabric close-up and the care text keep their approval
    assert changed["approved"] == 2 and changed["to_approve"] == 1

    assert b.get("/api/state").json()["checked"] is None, "a second visitor sees nothing of the first"
    again = a.post("/api/reset").json()
    assert again["checked"] is None and again["approved"] == 0 and again["selected"] == "today"


def test_the_stain_tested_weave_turns_one_text_right_and_one_wrong():
    client = TestClient(app)
    client.post("/api/check", json={"sheet": "today"})
    client.post("/api/approve")
    after = client.post("/api/check", json={"sheet": "stain_weave"}).json()
    verdicts = {p["id"]: p["result"]["verdict"] for p in after["pieces"]}
    assert (verdicts["txt14"], verdicts["txt15"]) == ("go", "held")
    assert "machine washable" in " ".join(
        line["text"] for p in after["pieces"] if p["id"] == "txt15" for line in p["result"]["recipe"]["lines"]
        if line["marked"])


def test_an_unknown_sheet_is_refused():
    assert TestClient(app).post("/api/check", json={"sheet": "../x"}).status_code == 422
