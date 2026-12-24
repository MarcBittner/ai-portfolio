import threading

import pytest
from fastapi.testclient import TestClient

from showchange import main, sample
from showchange.store import Store


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "store", Store(tmp_path / "a.db"))
    c = TestClient(main.app, headers={"x-workspace": "visitor-one"})
    c.post("/api/open", json={})
    return c


def req(state, rid="R1"):
    return next(r for r in state["world"]["requests"] if r["id"] == rid)


def approve(client, rid="R1"):
    state = client.post("/api/open", json={}).json()
    return client.post(f"/api/requests/{rid}/approve", json={"fingerprint": req(state, rid)["plan"]["fingerprint"]})


def test_the_guided_path(client):
    told = client.post("/api/requests/R1/rival", json={"item": "PRF7", "depot": "ATL", "qty": 10}).json()
    assert req(told)["plan"]["source"]["name"] == "Truck from Atlanta"  # the screen does not know yet
    stale = approve(client)
    assert stale.status_code == 409 and req(stale.json())["plan"]["source"]["name"] == "Truck from Denver"
    client.put("/api/fault", json={"fault": "lost_reply"})
    stopped = approve(client)
    assert stopped.status_code == 424 and req(stopped.json())["run"]["state"] == "stopped"
    done = client.post("/api/requests/R1/recover")
    assert done.status_code == 200 and req(done.json())["status"] == "done"
    assert len(done.json()["world"]["external"]) == 1
    assert approve(client).status_code == 409


def test_work_through_the_inbox(client):
    r = client.post("/api/work").json()
    assert (r["done"], r["asked"], r["waiting"]) == (["R2", "R9"], ["R3"], 9)
    assert client.post("/api/requests/R3/answer", json={"change": 0, "item": "PRF7"}).status_code == 422
    r = client.post("/api/requests/R3/answer", json={"change": 0, "item": "WSH9"}).json()
    assert req(r, "R3")["plan"]["verdict"] == "alone"


def test_a_server_that_slept_takes_the_browser_copy_back(client, tmp_path, monkeypatch):
    client.put("/api/fault", json={"fault": "lost_reply"})
    snapshot = approve(client).json()["world"]
    monkeypatch.setattr(main, "store", Store(tmp_path / "b.db"))
    assert client.post("/api/requests/R1/recover").status_code == 410
    assert client.post("/api/open", json={"snapshot": snapshot}).json()["restored"]
    assert client.post("/api/requests/R1/recover").status_code == 200


@pytest.mark.parametrize("bad", [{"stock": {}}, {"requests": 3}])
def test_a_broken_browser_copy_is_replaced_by_the_sample(client, bad):
    r = client.post("/api/open", json={"snapshot": bad}, headers={"x-workspace": "visitor-two"})
    assert r.status_code == 200 and not r.json()["restored"] and len(r.json()["world"]["requests"]) == 12


def test_visitors_do_not_see_each_other(client):
    approve(client)
    other = client.post("/api/open", json={}, headers={"x-workspace": "visitor-two"}).json()
    assert req(other)["status"] == "open"


def test_two_approvals_at_once_book_one_truck(client):
    fp = req(client.post("/api/open", json={}).json())["plan"]["fingerprint"]
    codes = []

    def go():
        codes.append(client.post("/api/requests/R1/approve", json={"fingerprint": fp}).status_code)
    threads = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(codes) == [200] + [409] * 5
    assert len(client.post("/api/open", json={}).json()["world"]["external"]) == 1


def test_your_own_email(client):
    body = {"order": "SO-4121", "sender": "production@riversidetheatre.example", "text": "Please add 4 hazers"}
    r = client.post("/api/requests", json=body)
    assert r.status_code == 201 and req(r.json(), r.json()["id"])["plan"]["verdict"] == "alone"
    assert client.post("/api/requests", json=body | {"text": "please add  4 HAZERS"}).status_code == 409
    assert client.post("/api/requests", json=body | {"order": "SO-1", "text": "x y z"}).status_code == 422
    nothing = client.post("/api/requests", json=body | {"text": "See you on Friday!"}).json()
    assert req(nothing, nothing["id"])["plan"]["verdict"] == "blocked"
    handed = client.post(f"/api/requests/{nothing['id']}/hand-over").json()
    assert handed["world"]["outbox"][-1]["to"] == "Rental rep on duty"


def test_bad_input_is_named(client):
    assert client.post("/api/requests/nope/approve", json={"fingerprint": "x"}).status_code == 404
    r = client.post("/api/requests/R1/rival", json={"item": "PRF7", "depot": "ATL", "qty": 99})
    assert r.status_code == 422 and "Only 14" in r.json()["detail"]
    assert client.post("/api/requests", content="x" * 3_100_000).status_code == 413
    assert client.post("/api/reset", headers={"x-workspace": "!"}).status_code == 422


def test_replay_shows_what_looser_limits_let_through(client):
    now = client.post("/api/replay", json={}).json()
    assert (now["alone"], now["mistakes"], now["needless"], now["read_right"]) == (2, 0, 1, 12)
    assert (now["advice"]["limit"], now["advice"]["value"]) == ("max_cost", 1400)
    loose = client.post("/api/replay", json={"max_value": 20000, "max_cost": 1500, "min_margin": 30,
                                             "min_notice": 0}).json()
    assert {x["id"] for x in loose["rows"] if x["mistake"]} == {"R8", "R11", "R12"}


def test_every_sample_has_a_hand_answer():
    assert set(sample.TRUTH) == {r.id for r in sample.seed().requests}


def test_a_late_model_answer_leaves_the_plan_on_the_screen_alone(client):
    client.post("/api/requests/R1/rival", json={"item": "PRF7", "depot": "ATL", "qty": 10})
    r = req(client.post("/api/requests/R1/read", json={"by": "model"}).json())
    assert r["plan"]["source"]["name"] == "Truck from Atlanta" and r["reading"]["by"] == "rules"
    approve(client)
    approve(client)
    assert client.post("/api/requests/R1/read", json={}).status_code == 409


def test_errors_are_said_in_plain_words(client):
    body = {"order": "SO-4121", "sender": "production@riversidetheatre.example", "text": "Please add 4 hazers"}
    for change, words in (({"text": "   "}, "Paste the email first"), ({"text": "x" * 3001}, "3,000 characters"),
                          ({"sender": "nobody"}, "address of the sender")):
        r = client.post("/api/requests", json=body | change)
        assert r.status_code == 422 and words in r.json()["detail"]
    r = client.post("/api/requests/R1/rival", json={"item": "PRF7", "depot": "ATL", "qty": 0})
    assert r.status_code == 422 and "from 1 to 100,000" in r.json()["detail"]


def test_a_full_list_still_fits_back_after_the_server_slept(client):
    last = None
    for i in range(80):
        r = client.post("/api/requests", json={"order": "SO-4118", "sender": "a@b.example",
                                               "text": f"Add 30 beams and {i} strobes " + "é " * 1400})
        if r.status_code != 201:
            break
        last = r.json()["world"]
    assert r.status_code == 409
    back = client.post("/api/open", json={"snapshot": last}, headers={"x-workspace": "visitor-two"})
    assert back.status_code == 200 and back.json()["restored"]


def test_the_server_makes_no_files_to_download():
    kept = (".csv", ".xlsx", ".pdf", ".zip", ".png")
    assert not [r.path for r in main.app.routes if r.path.endswith(kept)]
    assert not [f for f in (main.Path(main.__file__).parent / "static").rglob("*") if f.suffix in kept]
