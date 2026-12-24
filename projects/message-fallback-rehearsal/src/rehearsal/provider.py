"""A message provider and the phones behind it, with the faults a live one has.

What happens to an order is drawn from its own number, never from the settings, so that two
rehearsals differ only by what the integration does.
"""
import heapq
import random
from dataclasses import dataclass

from .relay import sign

RESEND = (5, 15, 45)  # seconds until a callback that got an error answer is sent again
CANCEL_FAILS = 0.15  # a cancelled message that still reaches the phone


@dataclass(frozen=True)
class Faults:
    timeouts: float = 4      # % of requests the provider takes but answers too late
    repeats: float = 9       # % of callbacks that come twice
    disorder: float = 6      # % of messages whose "sent" callback comes after "delivered"
    lost: float = 3          # % of delivery receipts that never come
    no_data: float = 12      # % of phones that cannot get a rich message for a while
    per_second: int = 34     # requests the provider takes in one second


class Loop:
    def __init__(self):
        self.now, self._n, self._heap = 0.0, 0, []

    def after(self, seconds: float, fn) -> None:
        self._n += 1
        heapq.heappush(self._heap, (self.now + seconds, self._n, fn))

    def run(self) -> None:
        while self._heap:
            self.now, _, fn = heapq.heappop(self._heap)
            fn()


class Provider:
    def __init__(self, faults: Faults, loop: Loop, log, secret: str):
        self.f, self.loop, self.log, self.secret = faults, loop, log, secret
        self.keys: dict[str, str] = {}
        self.messages: dict[str, dict] = {}
        self.posts: dict[tuple[str, str], int] = {}
        self.taken_from: dict[tuple[str, str], int] = {}
        self.phones: dict[str, dict] = {}
        self.second, self.taken = -1, 0
        self.webhook = None

    def _dice(self, *what) -> random.Random:
        return random.Random("/".join(map(str, what)))

    def phone(self, ref: str) -> dict:
        if ref not in self.phones:
            self.phones[ref] = self._phone(ref)
        return self.phones[ref]

    def _phone(self, ref: str) -> dict:
        d = self._dice(ref, "phone")
        roll, bad = d.random() * 100, self.f.no_data
        if roll < 1.5:
            return {"kind": "dead"}
        if roll < 3.5:
            return {"kind": "off", "until": d.uniform(100, 500)}
        if roll < 12:
            return {"kind": "no rich"}
        if roll < 12 + bad:
            return {"kind": "no data", "until": d.lognormvariate(4.1, 0.55)}
        return {"kind": "normal"}

    def post(self, key: str, ref: str, channel: str, answer) -> None:
        self.posts[(ref, channel)] = nth = self.posts.get((ref, channel), 0) + 1
        d = self._dice(ref, channel, "post", nth)
        if int(self.loop.now) != self.second:
            self.second, self.taken = int(self.loop.now), 0
        self.taken += 1
        if self.taken > self.f.per_second:
            wait = 2 + (self.taken - self.f.per_second) // self.f.per_second * 2 + d.random() * 4
            self.log(ref, "provider", "refused", code=429, retry_after=round(wait, 1))
            self.loop.after(0.1, lambda: answer({"code": 429, "retry_after": wait}))
            return
        if key in self.keys:
            message = self.keys[key]
            self.log(ref, "provider", "same key", message=message)
            self.loop.after(0.3, lambda: answer({"code": 202, "message": message}))
            return
        message = f"{'R' if channel == 'rich' else 'S'}-{len(self.messages) + 1:04d}"
        self.keys[key] = message
        self.messages[message] = {"ref": ref, "channel": channel, "state": "accepted", "cancelled": False, "held": ""}
        self.taken_from[(ref, channel)] = nth = self.taken_from.get((ref, channel), 0) + 1
        d = self._dice(ref, channel, "taken", nth)
        slow = self._dice(ref, channel, "timeout", nth).random() * 100 < self.f.timeouts
        self.log(ref, "provider", "accepted", message=message, channel=channel)
        if slow:
            self.loop.after(10, lambda: (self.log(ref, "you", "timeout", channel=channel), answer({"code": 504})))
        else:
            self.loop.after(0.2 + d.random() * 0.6, lambda: answer({"code": 202, "message": message}))
        self._deliver(message, d)

    def channel_of(self, message: str) -> str:
        return self.messages[message]["channel"]

    def _deliver(self, message: str, d: random.Random) -> None:
        m = self.messages[message]
        phone, rich = self.phone(m["ref"]), m["channel"] == "rich"
        travel = d.lognormvariate(1.0 if rich else 1.5, 0.5)
        fate = self._dice(m["ref"], m["channel"], "callbacks")
        late = fate.random() * 100 < self.f.disorder
        if phone["kind"] == "dead" or (rich and phone["kind"] == "no rich"):
            self._call(message, "sent", 1, fate)
            self.loop.after(4 + travel, lambda: self._fail(message, fate))
            return
        if (phone["kind"] == "off" or (rich and phone["kind"] == "no data")) and phone["until"] > self.loop.now:
            travel += phone["until"] - self.loop.now
            m["held"] = phone["kind"]
        self._call(message, "sent", travel + 3 + fate.random() * 4 if late else min(1, travel / 2), fate)
        self.loop.after(travel, lambda: self._arrive(message, fate))

    def _arrive(self, message: str, fate: random.Random) -> None:
        m = self.messages[message]
        if m["cancelled"] and fate.random() >= CANCEL_FAILS:
            return
        m["state"] = "delivered"
        self.log(m["ref"], "phone", "arrived", message=message, channel=m["channel"], held=m["held"])
        if fate.random() * 100 >= self.f.lost:
            self._call(message, "delivered", 0.5 + fate.expovariate(0.4), fate)

    def _fail(self, message: str, fate: random.Random) -> None:
        self.messages[message]["state"] = "failed"
        self._call(message, "failed", 0.5, fate)

    def _call(self, message: str, status: str, delay: float, fate: random.Random) -> None:
        event = {"id": f"{message}:{status}", "message": message, "status": status}
        good = sign(self.secret, event["id"] + message + status)
        self.loop.after(delay, lambda: self._callback(event, good, "callback"))
        if fate.random() * 100 < self.f.repeats:
            self.loop.after(delay + 1 + fate.random() * 5, lambda: self._callback(event, good, "same callback again"))

    def _callback(self, event: dict, signature: str, what: str, tries: int = 0) -> None:
        ref = self.messages[event["message"]]["ref"]
        self.log(ref, "provider", what, status=event["status"], message=event["message"])
        code = self.webhook(event, signature)
        if code != 200:
            self.log(ref, "you", "error answer", code=code, message=event["message"])
            if tries < len(RESEND):
                self.loop.after(RESEND[tries], lambda: self._callback(event, signature, "callback sent again", tries + 1))

    def forge(self, message: str) -> None:
        """Somebody who found the callback address says 'delivered' without the secret."""
        event = {"id": f"{message}:forged", "message": message, "status": "delivered"}
        self.log(self.messages[message]["ref"], "stranger", "forged callback", status="delivered", message=message)
        self.webhook(event, sign("a guess", event["id"]))

    def cancel(self, message: str, answer) -> None:
        m = self.messages[message]
        if m["state"] == "accepted":
            m["cancelled"] = True
        self.log(m["ref"], "provider", "cancel answer", message=message, state="cancelled" if m["cancelled"] else m["state"])
        self.loop.after(0.3, lambda: answer(m["state"]))
