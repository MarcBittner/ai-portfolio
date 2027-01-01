import threading

import pytest
from fastapi.testclient import TestClient

from rightchart import sample
from rightchart.main import app

c = TestClient(app)
ONE = sample.DAY_ONE.model_dump()


def body(**more):
    return {"files": None, "settings": ONE, "day_one": ONE, "limit": 4} | more


def test_health_and_sample():
    assert c.get("/health").json() == {"status": "ok"}
    r = c.post("/api/replay", json=body())
    assert r.status_code == 200 and r.json()["run"]["counts"]["right"] == 14


def test_own_files_give_the_same_answer_as_the_sample():
    files = c.get("/api/sample").json()["files"]
    a, b = (c.post("/api/replay", json=body(files=f)).json() for f in (None, files))
    assert a == b


@pytest.mark.parametrize("change", [{"window": 0}, {"zone": "Mars/Base"}, {"visit_field": "1; drop table visits"}])
def test_bad_settings_are_refused_in_words(change):
    r = c.post("/api/replay", json=body(settings=ONE | change))
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_bad_and_huge_files():
    files = {"feed": "x", "recordings": "y", "visits": ""}
    r = c.post("/api/replay", json=body(files=files))
    assert r.status_code == 422 and "MSH" in r.json()["detail"]
    r = c.post("/api/replay", json=body(files=files | {"feed": "x" * 3_000_000}))
    assert r.status_code == 413 and "too large" in r.json()["detail"]
    assert c.post("/api/replay", content=iter([b"{}"])).status_code == 411
    assert c.post("/api/replay", content=b"{", headers={"content-type": "application/json"}).status_code == 422


def test_sql_in_a_field_is_only_text():
    files = c.get("/api/sample").json()["files"]
    files["recordings"] = files["recordings"].replace("P1001", "P1001' OR '1'='1")
    r = c.post("/api/replay", json=body(files=files)).json()
    assert all(n["outcome"] == "held" for n in r["run"]["notes"] if n["clinician"].startswith("P1001"))


def test_two_visitors_do_not_touch_each_other():
    out = {}

    def go(name, field):
        out[name] = [c.post("/api/replay", json=body(settings=ONE | {"clinician_field": field})).json()["run"]["counts"]["held"] for _ in range(5)]

    t = [threading.Thread(target=go, args=a) for a in (("a", "PV1-7"), ("b", "AIP-3"))]
    [x.start() for x in t]
    [x.join() for x in t]
    assert out["a"] == [8] * 5 and out["b"] == [2] * 5


def test_send_and_handover():
    r = c.post("/api/send", json={"files": None, "day_one": ONE, "delivered": [], "confirmed": [], "drop_at": 4}).json()
    assert r["stopped"]
    t = c.post("/api/handover", json=body(delivered=r["delivered"], confirmed=r["confirmed"]))
    assert "still to send" in t.json()["text"]


def test_unknown_address_and_headers():
    assert c.get("/api/none").status_code == 404
    assert c.get("/api/sample").headers["cache-control"] == "private, no-store"
