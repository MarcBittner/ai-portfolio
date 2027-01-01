import pytest
from fastapi.testclient import TestClient

from poerp.api import create_app


@pytest.fixture
def web(desk):
    return TestClient(create_app(desk))


def test_the_guided_path(web):
    assert web.get("/health").status_code == 200
    state = web.post("/api/send", json={"mail": "m1"}).json()
    [order] = state["orders"]
    assert "11 lines are in the ERP" in order["sentence"] and "14.20" in order["sentence"]
    assert "15.10" in order["sentence"]
    state = web.post("/api/decide", json={"key": order["key"], "line": 7, "action": "agreed_price"}).json()
    assert "12 lines are in the ERP" in state["orders"][0]["sentence"]
    again = web.post("/api/again", json={"key": order["key"]}).json()
    assert again["outcome"]["outcome"] == "duplicate" and len(again["orders"]) == 1
    assert web.get("/api/order/page/2", params={"key": order["key"]}).headers["content-type"] == "image/png"
    assert web.post("/api/reset").json()["orders"] == []


def test_the_visitors_change_goes_the_whole_way(web):
    web.post("/api/send", json={"mail": "m2"})
    body = {"mail": "m2", "change": {"line": 1, "qty": 11, "send_as": "same"}}
    assert web.post("/api/send", json=body).json()["outcome"]["outcome"] == "conflict"
    body["change"]["send_as"] = "revision"
    out = web.post("/api/send", json=body).json()
    assert out["outcome"]["outcome"] == "revised" and out["orders"][0]["erp"]["revision"] == 2
    body["change"] = {"line": 1, "stock_boxes": 2, "send_as": "new"}
    out = web.post("/api/send", json=body).json()
    assert len(out["orders"]) == 2 and out["orders"][1]["lines"][0]["status"] == "held"


def test_bad_input_is_refused(web):
    assert web.post("/api/send", json={"mail": "m9"}).status_code == 422
    assert web.post("/api/send", json={"mail": "m2", "change": {"qty": 0}}).status_code == 422
    assert web.post("/api/send", json={"mail": "m2", "change": {"item": "nope"}}).status_code == 422
    assert web.post("/api/decide", json={"key": "x", "line": 1, "action": "ask"}).status_code == 404
