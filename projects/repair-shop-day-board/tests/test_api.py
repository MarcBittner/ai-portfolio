from fastapi.testclient import TestClient

from shop_day_board import core, gateway, shop
from shop_day_board.api import app

c = TestClient(app)


def test_health():
    d = c.get("/health").json()
    assert d["status"] == "ok" and d["orders"] == len(shop.ORDERS)


def test_board_lists_every_order():
    d = c.get("/api/board").json()
    assert {o["id"] for o in d} == set(shop.BY_ID)


def test_guided_releases_run():
    for g in c.get("/api/config").json()["guided"]:
        d = c.post("/api/check", json={"case_id": g["id"]}).json()
        assert d["verdict"] == core.BY_ID[g["id"]]["expected"]


def test_model_text_with_wrong_price_is_rejected(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("Your brakes are $499.00, reply YES.", "fallback", "free"))
    d = c.post("/api/text", json={"order_id": "RO-1041", "engine": "llm"}).json()
    assert d["llm"]["ok"] and not d["llm"]["valid"] and d["offline"]["valid"]


def test_model_text_with_right_total_is_accepted(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("Your brake job is $518.51 with tax. Reply YES.", "free", "x"))
    assert c.post("/api/text", json={"order_id": "RO-1041", "engine": "llm"}).json()["llm"]["valid"]


def test_gateway_error_falls_back(monkeypatch):
    def fail(*a, **k):
        raise gateway.GatewayError("busy")
    monkeypatch.setattr(gateway, "chat", fail)
    d = c.post("/api/text", json={"order_id": "RO-1042", "engine": "llm"}).json()
    assert d["llm"]["error"] == "busy" and d["offline"]["valid"]


def test_unknown_order_404():
    assert c.post("/api/text", json={"order_id": "RO-9"}).status_code == 404


def test_llm_release_explanation_rejected_when_it_invents_a_rule(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("WHY: [R99]\nFIX: [R99]", "fallback", "free"))
    d = c.post("/api/check", json={"case_id": "payment-test-red", "engine": "llm"}).json()
    assert d["llm"]["ok"] and not d["llm"]["valid"] and d["verdict"] == "block"
