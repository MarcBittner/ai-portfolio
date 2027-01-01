from fastapi.testclient import TestClient

from app.main import app
from app.presets import PRESETS

client = TestClient(app)


def post(path, **body):
    return client.post(path, json=body).json()


def test_two_visitors_do_not_see_each_others_changes():
    first = post("/api/state", changes=[])
    taken = post("/api/take", changes=[], change=PRESETS[0]["change"], who="Principal")
    assert taken["clashes"]["whole"] > first["clashes"]["whole"]
    assert post("/api/state", changes=[]) == first
    back = post("/api/undo", changes=taken["changes"], index=0)
    assert back == first


def test_preview_changes_nothing_and_refusals_are_plain():
    seen = post("/api/preview", changes=[], change=PRESETS[0]["change"])
    assert seen["after"] > seen["before"] and seen["change"]["new"] == "Physics B"
    assert "already teaches" in post("/api/preview", changes=[], change=PRESETS[2]["change"])["refused"]
    assert client.post("/api/state", json={"changes": [PRESETS[0]["change"]] * 13}).status_code == 422
    assert client.get("/api/start").json()["students"] == 600
    assert client.get("/").status_code == 200
