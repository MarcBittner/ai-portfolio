"""The yes is tied to what the person saw."""
import pytest

from liveyes.binding import Desk

SEEN = {"agent": "Your travel agent", "amount_cents": 48600, "payee": "Larkspur Rail", "purpose": "two tickets"}


@pytest.fixture
def desk():
    return Desk(b"k" * 32)


def use(desk, token, now=10, **changes):
    asked = {k: SEEN[k] for k in ("agent", "amount_cents", "payee")} | changes
    return desk.redeem(token, now=now, **asked)


def test_the_yes_works_once(desk):
    token = desk.sign(SEEN, not_after=600)
    assert use(desk, token) == "accepted"
    assert use(desk, token) == "already used"


def test_an_amount_changed_after_the_yes_is_refused(desk):
    assert use(desk, desk.sign(SEEN, not_after=600), amount_cents=486000) == "amount differs from what was approved"


def test_another_payee_is_refused(desk):
    assert use(desk, desk.sign(SEEN, not_after=600), payee="Someone Else") == "payee differs from what was approved"


def test_another_agent_is_refused(desk):
    assert use(desk, desk.sign(SEEN, not_after=600), agent="Another agent") == "a different agent is using it"


def test_a_late_use_is_refused(desk):
    assert use(desk, desk.sign(SEEN, not_after=600), now=601) == "too late, the yes has ended"


def test_an_edited_token_fails_the_signature(desk):
    token = desk.sign(SEEN, not_after=600).replace("48600", "99999")
    assert use(desk, token, amount_cents=99999) == "the signature does not match"


def test_a_refused_try_does_not_spend_the_yes(desk):
    token = desk.sign(SEEN, not_after=600)
    use(desk, token, amount_cents=1)
    assert use(desk, token) == "accepted"
