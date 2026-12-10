import threading

import pytest

from mandate_api.agent import draft_by_rules, draft_mandate
from mandate_api.core import ApiError, Wallet
from mandate_api.evaluate import TEST_PAN, buy, run_eval, setup
from mandate_api.telemetry import scrub


def test_eval_gate():
    assert run_eval()["gate"] == "pass"


def test_idempotency_replays_and_conflicts():
    w = Wallet()
    _, m = setup(w)
    a = w.create_intent(m["mandate_id"], "shopper", "greenbasket", 1000, "x", "same")
    b = w.create_intent(m["mandate_id"], "shopper", "greenbasket", 1000, "x", "same")
    assert a["intent_id"] == b["intent_id"] and b["replayed"]
    assert m["spent_cents"] == 1000
    with pytest.raises(ApiError) as e:
        w.create_intent(m["mandate_id"], "shopper", "greenbasket", 2000, "x", "same")
    assert e.value.code == "idempotency_conflict"


def test_concurrent_purchases_cannot_overspend():
    w = Wallet()
    _, m = setup(w)
    threads = [threading.Thread(target=buy, args=(w, m), kwargs={"amount": 4000}) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert m["spent_cents"] == 12000


def test_three_wrong_codes_lock_the_card():
    w = Wallet()
    card = w.enroll_card(TEST_PAN)
    wrong = "000000" if card["otp"] != "000000" else "111111"
    for _ in range(3):
        with pytest.raises(ApiError):
            w.verify_card(card["card_id"], wrong, w.attest(card, card["challenge"]))
    with pytest.raises(ApiError) as e:
        w.verify_card(card["card_id"], card["otp"], w.attest(card, card["challenge"]))
    assert e.value.code == "card_locked"


def test_mandate_signature_covers_the_terms():
    w = Wallet()
    card, _ = setup(w)
    m = w.create_mandate(card["card_id"], "shopper", ["greenbasket"], 100, 100, 100, 1)
    signature = w.attest(card, w.mandate_text(m))
    m["total_cents"] = 100_000
    with pytest.raises(ApiError):
        w.approve_mandate(m["mandate_id"], signature)


def test_scrub_removes_card_numbers():
    assert TEST_PAN not in str(scrub({"a": [f"card {TEST_PAN}", "4111 1111 1111 1111"]}))
    assert "4111 1111" not in str(scrub("4111 1111 1111 1111"))


def test_draft_from_a_sentence():
    t = draft_by_rules("Let it order from Greenbasket and Papertown, up to $60 per order and $150 this week. Ask me over $50.")
    assert t == {"merchants": ["greenbasket", "papertown"], "per_purchase_cents": 6000, "total_cents": 15000, "confirm_over_cents": 5000, "days": 7}


def test_model_cannot_raise_a_limit(monkeypatch):
    from mandate_api import llm

    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('{"merchants":["quickgift"],"per_purchase_cents":900000}', "t", "m"))
    d = draft_mandate("Greenbasket, up to $60 per order", True)
    assert d["terms"]["per_purchase_cents"] == 6000 and d["terms"]["merchants"] == ["greenbasket"]
    assert d["rejected"]
