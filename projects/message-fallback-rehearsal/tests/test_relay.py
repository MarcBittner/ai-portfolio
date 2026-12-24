"""The integration against a scripted provider: one test for each safeguard, off and on."""
import pytest

from rehearsal.provider import Loop
from rehearsal.relay import Options, Relay, sign


class Script:
    """Answers each send with the next line of the script and remembers what was asked."""

    def __init__(self, loop, answers, cancel="cancelled"):
        self.loop, self.answers, self.cancel_state = loop, list(answers), cancel
        self.sent, self.cancelled = [], []

    def post(self, key, ref, channel, answer):
        self.sent.append((round(self.loop.now, 1), key, channel))
        self.loop.after(0, lambda: answer(self.answers.pop(0)))

    def cancel(self, message, answer):
        self.cancelled.append(message)
        answer(self.cancel_state)

    def channel_of(self, message):
        return "rich" if message.startswith("R") else "sms"


R1, S1, S2 = ({"code": 202, "message": m} for m in ("R1", "S1", "S2"))


def start(options, *answers, cancel="cancelled"):
    loop = Loop()
    provider = Script(loop, answers, cancel)
    relay = Relay(options, loop, provider, lambda *a, **k: None, "s")
    relay.submit("D-1")
    return loop, provider, relay


def tell(relay, status, message="R1", event=None, secret="s"):
    e = {"id": event or f"{message}:{status}", "message": message, "status": status}
    return relay.callback(e, sign(secret, e["id"] + message + status))


def sms(provider):
    return [s for s in provider.sent if s[2] == "sms"]


@pytest.mark.parametrize("same_key, keys", [(False, ["D-1/rich/1", "D-1/rich/2"]), (True, ["D-1/rich", "D-1/rich"])])
def test_a_retry_after_a_timeout_carries_the_same_key_only_when_told_to(same_key, keys):
    loop, p, relay = start(Options(same_key=same_key, fallback_after=600), {"code": 504}, R1)
    loop.after(5, lambda: tell(relay, "delivered"))
    loop.run()
    assert [k for _, k, _ in p.sent] == keys


@pytest.mark.parametrize("once, count", [(False, 2), (True, 1)])
def test_a_repeated_failed_callback_sends_one_sms_or_two(once, count):
    loop, p, relay = start(Options(once_forward=once), R1, S1, S2)
    loop.after(1, lambda: tell(relay, "failed"))
    loop.after(2, lambda: tell(relay, "failed"))
    loop.run()
    assert len(sms(p)) == count


@pytest.mark.parametrize("once, count", [(False, 2), (True, 1)])
def test_a_failed_callback_after_the_sms_went_out_sends_a_second_one_or_not(once, count):
    loop, p, relay = start(Options(once_forward=once, fallback_after=5), R1, S1, S2)
    loop.after(8, lambda: tell(relay, "failed"))
    loop.run()
    assert len(sms(p)) == count


@pytest.mark.parametrize("forward, count", [(False, 1), (True, 0)])
def test_an_old_sent_after_delivered(forward, count):
    loop, p, relay = start(Options(once_forward=forward), R1, S1)
    loop.after(1, lambda: tell(relay, "delivered"))
    loop.after(2, lambda: tell(relay, "sent"))
    loop.run()
    assert len(sms(p)) == count


@pytest.mark.parametrize("signed, code, count", [(False, 200, 0), (True, 401, 1)])
def test_a_forged_delivered_stops_the_sms_only_when_signatures_are_not_checked(signed, code, count):
    loop, p, relay = start(Options(signed_only=signed), R1, S1)
    loop.after(1, lambda: codes.append(tell(relay, "delivered", secret="guess")))
    codes = []
    loop.run()
    assert (codes, len(sms(p))) == ([code], count)


def test_cancel_first_sends_no_sms_when_the_provider_already_delivered():
    loop, p, _ = start(Options(cancel_first=True), R1, S1, cancel="delivered")
    loop.run()
    assert (p.cancelled, sms(p)) == (["R1"], [])
    loop, p, _ = start(Options(cancel_first=True), R1, S1, cancel="cancelled")
    loop.run()
    assert (p.cancelled, len(sms(p))) == (["R1"], 1)
    loop, p, _ = start(Options(cancel_first=False), R1, S1, cancel="delivered")
    loop.run()
    assert (p.cancelled, len(sms(p))) == ([], 1)


def test_busy_provider_quick_tries_give_up_and_waiting_gets_through():
    busy = {"code": 429, "retry_after": 7}
    loop, p, _ = start(Options(), busy, busy, busy, busy, R1)
    loop.run()
    assert len(p.sent) == 4 and p.answers == [R1]
    loop, p, _ = start(Options(honour_wait=True, fallback_after=600), *[busy] * 5, R1, S1)
    loop.run()
    assert [s[0] for s in p.sent][:6] == [0, 7, 14, 21, 28, 35]


def test_the_first_sent_of_the_sms_is_news_although_the_rich_message_was_sent_too():
    lines = []
    loop = Loop()
    relay = Relay(Options(once_forward=True, fallback_after=5), loop, Script(loop, [R1, S1]), lambda ref, who, what, **k: lines.append((what, k.get("message"), k.get("was"))), "s")
    relay.submit("D-1")
    for at, status, message in ((1, "sent", "R1"), (8, "sent", "S1"), (9, "delivered", "S1"), (10, "delivered", "R1")):
        loop.after(at, lambda s=status, m=message: tell(relay, s, m))
    loop.run()
    assert [x for x in lines if x[1]] == [("status", "R1", "new"), ("status", "S1", "new"), ("status", "S1", "sent"), ("status", "R1", "sent")]


def test_a_receipt_for_a_message_not_known_yet_is_answered_404_so_that_it_is_sent_again():
    _, _, relay = start(Options(), R1)
    assert tell(relay, "delivered", "R9") == 404


def test_the_sms_waits_for_the_set_time():
    loop, p, _ = start(Options(fallback_after=90), R1, S1)
    loop.run()
    assert sms(p)[0][0] == 90
