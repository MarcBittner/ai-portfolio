from fastapi.testclient import TestClient

from voteloader.api import create_app
from voteloader.names import name_key


def client():
    return TestClient(create_app(":memory:"))


def failing(state):
    return {c["key"]: c["failing"] for c in state["checks"]}


def resolve(c, state=None):
    state = state or c.post("/api/load").json()
    ruiz = next(o for o in state["officeholders"] if o["district"] == "HD-01")
    for held in failing(state)["matched"]:
        state = c.post("/api/link", json={"row_id": held["id"], "officeholder_id": ruiz["id"]}).json()
        if not failing(state)["matched"]:
            break
    for row in failing(state)["term"]:
        state = c.post("/api/drop", json={"row_id": row["id"]}).json()
    for d in failing(state)["agree"]:
        state = c.post("/api/rule", json={"bill": d["bill"], "officeholder_id": d["officeholder_id"], "vote": "yes"}).json()
    for w in failing(state)["winners"]:
        state = c.post("/api/winner", json={"district": w["district"]}).json()
    return state


def test_name_key_ignores_order_accents_suffix_and_nickname():
    assert name_key("Cardenas Ruiz, Ana") == name_key("Ana Cárdenas Ruiz")
    assert name_key("Samuel Whitfield Jr.") == name_key("Whitfield, Sam")
    assert name_key("BOB TRAN") == name_key("Robert Tran")
    assert name_key("A. C. Ruiz") != name_key("Ana Cárdenas Ruiz")


def test_first_load_holds_each_problem():
    found = failing(client().post("/api/load").json())
    assert [(f["district"], f["raw_name"]) for f in found["matched"]] == [("HD-01", "A. C. Ruiz"), ("HD-01", "Ruiz, A. C.")]
    assert [f["name"] for f in found["term"]] == ["Gordon Pike"]
    assert [(f["bill"], f["name"]) for f in found["agree"]] == [("SB 88", "Samuel Whitfield Jr.")]
    assert [f["bill"] for f in found["totals"]] == ["HB 214", "SB 88"]
    assert [f["candidate"] for f in found["winners"]] == ["JORDAN AVERY"]


def test_one_link_covers_both_spellings_of_initials():
    c = client()
    held = failing(c.post("/api/load").json())["matched"]
    state = c.post("/api/link", json={"row_id": held[0]["id"], "officeholder_id": 1}).json()
    assert failing(state)["matched"] == []


def test_publish_blocked_until_checks_pass_then_shows_records():
    c = client()
    loaded = c.post("/api/load").json()
    assert c.post("/api/publish").status_code == 409
    assert not any(failing(resolve(c, loaded)).values())
    state = c.post("/api/publish").json()
    ruiz = next(r for r in state["table"] if r["district"] == "HD-01")
    assert ruiz["votes"] == {"HB 214": "yes", "SB 88": "yes"} and ruiz["record"] == "2 of 2"
    assert any("Gordon Pike" in t for t in state["limits"])


def test_next_load_reuses_the_link():
    c = client()
    resolve(c)
    state = c.post("/api/load").json()
    assert state["last_load"] == {"vote_rows_read": 7, "new_rows": 7, "precinct_rows": 0}
    assert not any(failing(state).values())
    assert c.post("/api/load").json()["last_load"]["new_rows"] == 0


def test_bad_actions_are_refused():
    c = client()
    state = c.post("/api/load").json()
    held = failing(state)["matched"][0]
    assert c.post("/api/link", json={"row_id": held["id"], "officeholder_id": 2}).status_code == 409
    assert c.post("/api/drop", json={"row_id": 2}).status_code == 409
    assert c.post("/api/winner", json={"district": "HD-02"}).status_code == 409
    assert c.post("/api/reset").json()["loads"] == 0
