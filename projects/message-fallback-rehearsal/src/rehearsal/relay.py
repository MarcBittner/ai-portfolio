"""The integration under test: sends a notice as a rich message and falls back to SMS.

Each safeguard is a real code path. Switched off, the code does what integrations without it do.
It talks to a provider through three calls (post, cancel, and signed callbacks), and takes time
from the loop it is given, so the rehearsal can run ten minutes of traffic in a moment.
"""
import hashlib
import hmac
from dataclasses import dataclass, field

RANK = {"accepted": 0, "sent": 1, "failed": 2, "delivered": 3, "read": 4}
MAX_ATTEMPTS = 4


@dataclass(frozen=True)
class Options:
    same_key: bool = False       # one idempotency key for every try of the same message
    once_forward: bool = False   # each callback once, and a status never moves backwards
    signed_only: bool = False    # refuse callbacks whose signature is wrong
    cancel_first: bool = False   # cancel the rich message before the SMS goes out
    honour_wait: bool = False    # wait as long as the provider's 429 answer says
    fallback_after: int = 30     # seconds without a delivery receipt before the SMS


@dataclass
class Order:
    ref: str
    channel: str = "rich"
    status: str = "new"
    message: str = ""
    seen: set = field(default_factory=set)
    states: dict = field(default_factory=dict)  # the last status of each message


def sign(secret: str, body: str) -> str:
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()


class Relay:
    def __init__(self, options: Options, loop, provider, log, secret: str):
        self.o, self.loop, self.provider, self.log, self.secret = options, loop, provider, log, secret
        self.orders: dict[str, Order] = {}
        self.by_message: dict[str, Order] = {}

    def submit(self, ref: str) -> None:
        self.orders[ref] = Order(ref)
        self._send(self.orders[ref], "rich", 1)

    def _send(self, order: Order, channel: str, attempt: int) -> None:
        key = f"{order.ref}/{channel}" if self.o.same_key else f"{order.ref}/{channel}/{attempt}"
        self.log(order.ref, "you", "send", channel=channel, attempt=attempt, key=key)
        self.provider.post(key, order.ref, channel, lambda answer: self._answered(order, channel, attempt, answer))

    def _answered(self, order: Order, channel: str, attempt: int, answer: dict) -> None:
        if answer["code"] == 202:
            order.message = answer["message"]
            self.by_message[order.message] = order
            if channel == "rich":
                self.loop.after(self.o.fallback_after, lambda: self._no_receipt(order))
            return
        if answer["code"] == 429 and self.o.honour_wait:
            self.loop.after(answer["retry_after"], lambda: self._send(order, channel, attempt))
            return
        if attempt < MAX_ATTEMPTS:
            self.loop.after(1 if answer["code"] == 429 else 2 ** attempt, lambda: self._send(order, channel, attempt + 1))
        elif channel == "rich" and answer["code"] != 429:
            self._fall_back(order, "every try failed")
        else:
            self.log(order.ref, "you", "gave up", channel=channel, code=answer["code"])

    def callback(self, event: dict, signature: str) -> int:
        order = self.by_message.get(event["message"])
        if order is None:
            return 404
        if self.o.signed_only and not hmac.compare_digest(signature, sign(self.secret, event["id"] + event["message"] + event["status"])):
            self.log(order.ref, "you", "refused callback", status=event["status"], message=event["message"])
            return 401
        was = order.states.get(event["message"], "new")
        too_late = event["status"] == "failed" and order.channel == "sms" and self.provider.channel_of(event["message"]) == "rich"
        if self.o.once_forward and (event["id"] in order.seen or too_late or RANK[event["status"]] <= RANK.get(was, -1)):
            self.log(order.ref, "you", "ignored callback", status=event["status"], message=event["message"])
            return 200
        order.seen.add(event["id"])
        self.log(order.ref, "you", "status", status=event["status"], message=event["message"], was=was)
        order.status = order.states[event["message"]] = event["status"]
        if event["status"] == "failed" and self.provider.channel_of(event["message"]) == "rich":
            self._fall_back(order, "failed callback")
        return 200

    def _no_receipt(self, order: Order) -> None:
        if order.channel == "rich" and order.status not in ("delivered", "read"):
            self._fall_back(order, "no delivery receipt")

    def _fall_back(self, order: Order, why: str) -> None:
        order.channel = "sms"
        if not (self.o.cancel_first and order.message) or why == "failed callback":
            self._send_sms(order, why)
            return
        self.log(order.ref, "you", "cancel", message=order.message)

        def cancelled(state: str) -> None:
            if state in ("delivered", "read"):
                order.status = state
                self.log(order.ref, "you", "no fallback", why="the provider says it was delivered")
            else:
                self._send_sms(order, why)
        self.provider.cancel(order.message, cancelled)

    def _send_sms(self, order: Order, why: str) -> None:
        self.log(order.ref, "you", "fallback", why=why, status=order.status)
        self._send(order, "sms", 1)
