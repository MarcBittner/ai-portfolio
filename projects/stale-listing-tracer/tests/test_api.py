from concurrent.futures import ThreadPoolExecutor

import logs
from fastapi.testclient import TestClient

from listingtracer.main import app

client = TestClient(app)


def investigate(**body):
    return client.post("/api/investigate", json=body)


def verdict(body, home):
    return next(h["verdict"] for h in body["homes"] if h["home"] == home)


def test_two_visitors_repair_at_once_and_do_not_meet():
    first = investigate().json()["homes"][0]["home"]

    def visit(fix):
        return verdict(investigate(actions=[{"type": "repair", "homes": [first]}] if fix else []).json(), first)

    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(visit, [True, False] * 12)) == ["right", "wrong"] * 12


def test_a_pasted_log_is_traced_with_its_own_line_numbers():
    r = investigate(log="oops\n" + logs.log(logs.LATE_AT_STORE)).json()
    assert r["problems"] == [{"line": 1, "reason": "not JSON"}]
    assert r["homes"][0]["faults"][0]["evidence"] == [6, 10] and '"ver": 7' in r["log"]["6"]


def test_input_that_cannot_work_is_refused_with_a_reason():
    assert "Line 1: not JSON" in investigate(log="hello").json()["detail"]
    assert investigate(log="").status_code == 422
    assert investigate(actions=[{"type": "delete", "home": "x"}]).status_code == 422
    assert investigate(actions=[{"type": "evict", "home": "nope"}]).status_code == 409
    line = logs.log(logs.START)
    assert "limit is 5000" in investigate(log="\n".join([line] * 5001)).json()["detail"]
    assert client.post("/api/investigate", content=b"x" * 4_000_001).status_code == 413
    assert client.post("/api/compare", json={"days": {"retry": -1}}).status_code == 422


def test_limits_are_explained_in_plain_words_and_the_input_is_not_sent_back():
    r = investigate(log="x" * 1_500_001)
    assert r.status_code == 422 and r.json() == {"detail": "The log is too large. Send at most 1.5 MB."}
    r = investigate(actions=[{"type": "evict", "home": "H-1001"}] * 101)
    assert r.json() == {"detail": "A log takes at most 100 repairs. Undo the last one."}
    assert client.post("/api/compare", json={"days": {"retry": -1}}).json()["detail"].startswith("days retry: ")


def test_the_sample_can_be_pasted_back():
    text = client.get("/api/sample").text
    pasted, own = investigate(log=text).json(), investigate().json()
    assert pasted["homes"] == own["homes"]
    assert client.post("/api/compare", json={"log": text}).json() == client.post("/api/compare", json={}).json()
