from fastapi.testclient import TestClient

from desk.api import app
from desk.engine import Desk, Signer, launch_night


def signer(**changes):
    base = dict(name="Jordan Rivera", birth_date="1991-04-17", street="42 Chestnut Street", state="PA", email="j@example.org")
    return Signer(**(base | changes))


def test_one_person_counts_once_even_when_retyped():
    desk = Desk()
    assert desk.sign(signer())["outcome"] == "counted"
    again = desk.sign(signer(name="JORDAN  RIVERA", street="42 chestnut street.", email="other@example.org", device="d2"))
    assert again["reason"] == "duplicate"
    assert desk.summary()["counted"] == 1


def test_eligibility_and_attack_signals():
    cases = {
        "underage": signer(birth_date="2010-11-08"),
        "not_citizen": signer(citizen=False),
        "out_of_state": signer(state="OH"),
        "takeover": signer(new_device=True, email_changed=True),
        "failed_identity": signer(document_score=0.2),
        "bot_speed": signer(form_seconds=1),
        "throwaway_email": signer(email="a@tempbox.test"),
        "low_confidence": signer(document_score=0.7),
    }
    for reason, s in cases.items():
        assert Desk().sign(s)["reason"] == reason
    assert Desk().sign(signer(birth_date="2010-11-07"))["outcome"] == "counted"


def test_takeover_does_not_block_the_real_owner():
    desk = Desk()
    desk.sign(signer(new_device=True, email_changed=True))
    assert desk.sign(signer())["outcome"] == "counted"


def test_vendor_outage_fails_closed():
    desk = Desk()
    desk.vendor_up = False
    result = desk.sign(signer())
    assert result["reason"] == "vendor_down" and desk.summary()["counted"] == 0
    try:
        desk.review(result["receipt"], True)
        raise AssertionError("approved during outage")
    except ValueError:
        pass
    desk.vendor_up = True
    desk.review(result["receipt"], True)
    assert desk.summary()["counted"] == 1


def test_launch_night_counts_only_genuine_signers_and_bounds_the_flood():
    desk = Desk()
    launch_night(desk)
    s = desk.summary()
    by_reason = {r["reason"]: r["count"] for r in s["reasons"]}
    assert s["counted"] <= 123
    assert by_reason["rate_limited"] == 280
    assert by_reason["duplicate"] == 12
    assert by_reason["takeover"] == 6
    assert s["counted"] + s["held"] + s["refused"] == s["attempts"]
    assert desk.verify()["intact"]
    launch_night(desk)
    assert desk.verify()["intact"]


def test_altered_record_is_found_and_restored():
    desk = Desk()
    desk.sign(signer())
    desk.sign(signer(citizen=False))
    assert desk.tamper() == 2
    assert desk.verify() == {"intact": False, "checked": 2, "broken_at": 2}
    desk.restore()
    assert desk.verify()["intact"]


def test_ledger_holds_no_personal_details():
    desk = Desk()
    desk.sign(signer())
    stored = str(desk.entries) + str(desk.people) + str(desk.devices.values())
    for secret in ("Jordan", "Chestnut", "1991", "example.org"):
        assert secret not in stored


def test_api_keeps_visitors_apart_and_rejects_bad_input():
    body = dict(name="Jordan Rivera", birth_date="1991-04-17", street="42 Chestnut Street", state="PA", email="j@example.org", citizen=True, device="browser-1", form_seconds=30)
    a, b = TestClient(app), TestClient(app)
    receipt = a.post("/api/sign", json=body).json()["receipt"]
    assert a.get(f"/api/receipt/{receipt}").json()["outcome"] == "counted"
    assert b.get(f"/api/receipt/{receipt}").status_code == 404
    assert a.post("/api/sign", json=body | {"birth_date": "not a date"}).status_code == 422
    assert a.get("/health").json() == {"ok": True}
    assert "Petition integrity desk" in a.get("/").text
