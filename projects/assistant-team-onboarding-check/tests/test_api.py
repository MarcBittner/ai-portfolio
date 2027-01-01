from fastapi.testclient import TestClient

from teamonboard.api import app


def client():
    c = TestClient(app)
    c.get("/")
    return c


def test_health_and_page():
    c = client()
    assert c.get("/health").json() == {"ok": True}
    assert "Turn it into settings" in c.get("/").text


def test_switch_on_and_take_back_belong_to_one_visitor():
    a, b = client(), client()
    body = {"request": "surgery", "given": "own_without"}
    first = a.post("/api/plan", json=body).json()
    assert first["get_all"] == 11 and "11 people get everything they asked for today" in first["sentence"]
    on = a.post("/api/switch-on", json=body).json()
    assert on["record"][0]["number"] == 1
    assert a.post("/api/plan", json=body).json()["can_switch_on"] is False
    assert b.post("/api/plan", json=body).json()["can_switch_on"] is True
    assert b.get("/api/record").json()["record"] == []
    assert a.post("/api/take-back/1").json()["record"][0]["taken_back"]
    assert a.post("/api/take-back/1").status_code == 409
    assert a.post("/api/take-back/7").status_code == 404


def test_a_second_change_on_the_same_role_blocks_the_first_until_taken_back():
    c = client()
    c.post("/api/switch-on", json={"request": "surgery", "given": "own_without"})
    c.post("/api/switch-on", json={"request": "billing", "given": "own_without"})
    assert c.post("/api/take-back/1").status_code == 200


def test_reset_brings_back_the_first_visit():
    c = client()
    body = {"request": "surgery", "given": "own_without"}
    c.post("/api/switch-on", json=body)
    c.post("/api/reset")
    assert c.get("/api/record").json()["record"] == []
    assert c.post("/api/plan", json=body).json()["can_switch_on"] is True


def test_bad_input_is_refused():
    c = client()
    assert c.post("/api/plan", json={"request": "nobody", "given": "own"}).status_code == 404
    assert c.post("/api/plan", json={"request": "surgery", "given": "x"}).status_code == 422
