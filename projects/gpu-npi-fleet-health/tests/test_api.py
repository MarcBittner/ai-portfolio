from fastapi.testclient import TestClient

from gpu_npi import api, llm

c = TestClient(api.app)


def test_health_and_index():
    assert c.get("/health").json() == {"status": "ok"}
    assert "gpu-npi-fleet-health" in c.get("/").text


def test_qualify_and_unknown_lot():
    r = c.post("/api/qualify", json={"lot": "lot-b"}).json()
    assert r["verdict"] == "REJECT_LOT"
    assert c.post("/api/qualify", json={"lot": "nope"}).status_code == 404


def test_ticket_for_lot_and_fleet_and_healthy_404():
    t = c.post("/api/ticket", json={"source": "lot-a", "id": "g15"}).json()
    assert t["owner"] == "vendor RMA" and t["summary"]["source"].startswith("offline")
    f = c.post("/api/ticket", json={"source": "fleet", "id": "p31"}).json()
    assert f["state"] == "failing"
    assert c.post("/api/ticket", json={"source": "fleet", "id": "p01"}).status_code == 404
    assert c.post("/api/ticket", json={"source": "lot-a", "id": "g01"}).status_code == 404


def _reply(text):
    return lambda *a, **k: llm.Reply(text, "fallback", "small model")


def test_model_summary_kept_when_ids_and_numbers_match(monkeypatch):
    monkeypatch.setattr(llm, "chat", _reply("g15 has a memory fault, ECC at 140/h; return it to the vendor."))
    t = c.post("/api/ticket", json={"source": "lot-a", "id": "g15", "use_llm": True}).json()
    assert t["summary"]["text"].startswith("g15 has a memory") and t["summary"]["source"] == "small model"


def test_model_summary_rejected_for_invented_number(monkeypatch):
    monkeypatch.setattr(llm, "chat", _reply("g15 shows ECC at 9999/h."))
    t = c.post("/api/ticket", json={"source": "lot-a", "id": "g15", "use_llm": True}).json()
    assert "rejected" in t["summary"]["source"] and "140" in t["summary"]["text"]


def test_model_summary_rejected_without_id(monkeypatch):
    monkeypatch.setattr(llm, "chat", _reply("The card is bad."))
    t = c.post("/api/ticket", json={"source": "lot-a", "id": "g15", "use_llm": True}).json()
    assert "rejected" in t["summary"]["source"]


def test_no_model_is_offline(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    t = c.post("/api/ticket", json={"source": "lot-a", "id": "g15", "use_llm": True}).json()
    assert t["summary"]["source"].startswith("offline")


def test_rate_limit_falls_back_to_offline(monkeypatch):
    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", boom)
    t = c.post("/api/ticket", json={"source": "lot-a", "id": "g15", "use_llm": True}).json()
    assert "busy" in t["summary"]["source"] and "140" in t["summary"]["text"]


def test_truncated_model_summary_is_trimmed_to_complete_sentence(monkeypatch):
    monkeypatch.setattr(llm, "chat", _reply("g15 has a memory fault at 140/h. It then went on and"))
    t = c.post("/api/ticket", json={"source": "lot-a", "id": "g15", "use_llm": True}).json()
    assert t["summary"]["text"] == "g15 has a memory fault at 140/h."


def test_model_summary_without_class_word_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", _reply("g15 is fine at 140/h."))
    t = c.post("/api/ticket", json={"source": "lot-a", "id": "g15", "use_llm": True}).json()
    assert "rejected" in t["summary"]["source"]
