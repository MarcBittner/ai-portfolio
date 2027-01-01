"""Put the calls together: one SIP dialog seen from two points, and the second dialog behind the SBC."""

import re
from collections import Counter
from dataclasses import dataclass, field

from .capture import Stream, View, clock_offset
from .sip import Message, is_private

SAME = 0.25  # a resend follows after 0.5 s at the earliest, so closer copies are one packet
LEG_GAP = 5.0


@dataclass
class Event:
    t: float  # on the SBC clock
    message: Message
    inbound: bool
    outside: bool
    sbc: bool


@dataclass
class Dialog:
    call_id: str
    events: list[Event] = field(default_factory=list)
    at_outside: bool = False
    at_sbc: bool = False
    our_outside: str = ""
    our_sbc: str = ""

    def find(self, method: str, status: int | range = 0, inbound: bool | None = None, cseq: int | None = None) -> list[Event]:
        wanted = status if isinstance(status, range) else range(status, status + 1)
        return [e for e in self.events if e.message.method == method and e.message.status in wanted
                and (inbound is None or e.inbound == inbound) and (cseq is None or e.message.cseq == cseq)]

    @property
    def invite(self) -> Event | None:
        found = self.find("INVITE")
        return found[0] if found else None

    @property
    def final(self) -> Event | None:
        """The answer to the first INVITE; a request for a password is not one."""
        if not self.invite:
            return None
        found = self.find("INVITE", range(200, 700))
        return next((e for e in found if e.message.status not in (401, 407)), None)

    @property
    def far(self) -> str:
        first = self.events[0]
        return first.message.src if first.inbound else first.message.dst


@dataclass
class Call:
    carrier: Dialog
    connect: Dialog | None


@dataclass
class Scene:
    outside: View | None
    sbc: View | None
    offset: float
    offset_sure: bool
    calls: list[Call]

    def sbc_covers(self, t: float) -> bool:
        return bool(self.sbc and self.sbc.packets and self.sbc.first <= t <= self.sbc.last)

    def outside_covers(self, t: float) -> bool:
        o = self.outside
        return bool(o and o.packets and o.first + self.offset <= t <= o.last + self.offset)


def build(outside: View | None, sbc: View | None, ours: frozenset[str] = frozenset()) -> Scene:
    offset, sure = clock_offset(outside, sbc) if outside and sbc else (0.0, False)
    dialogs: dict[str, Dialog] = {}
    groups = {"outside": _by_call(outside), "sbc": _by_call(sbc)}
    for call_id in {**groups["sbc"], **groups["outside"]}:
        here, there = groups["outside"].get(call_id, []), groups["sbc"].get(call_id, [])
        d = Dialog(call_id, at_outside=bool(here), at_sbc=bool(there))
        if there:
            d.our_sbc = _our_address(there, sbc, ours)
        if here:
            d.our_outside = _paired_address(here, there, d.our_sbc) or _our_address(here, outside, ours)
        d.events = _merge(here, there, d, offset)
        dialogs[call_id] = d
    return Scene(outside, sbc, offset, sure, _join_legs(list(dialogs.values())))


def _by_call(view: View | None) -> dict[str, list[Message]]:
    out: dict[str, list[Message]] = {}
    for m in view.messages if view else []:
        out.setdefault(m.call_id, []).append(m)
    return {k: v for k, v in out.items() if any(m.method in ("INVITE", "BYE") for m in v)}


def _our_address(messages: list[Message], view: View, ours: frozenset[str]) -> str:
    first = next((m for m in messages if m.method == "INVITE" and not m.status), messages[0])
    ends = (first.dst, first.src)
    for end in ends:
        if end in ours:
            return end
    private = [end for end in ends if is_private(end)]
    if len(private) == 1:
        return private[0]
    busy = Counter(end for m in {(m.call_id, m.src, m.dst) for m in view.messages} for end in {m[1], m[2]})
    return max(ends, key=lambda end: busy[end])


def _paired_address(here: list[Message], there: list[Message], our_sbc: str) -> str:
    """The address the firewall gives us outside, read from a message that was seen on both sides."""
    known = {m.key: m for m in there}
    for m in here:
        twin = known.get(m.key)
        if twin:
            return m.dst if twin.dst == our_sbc else m.src
    return ""


def _merge(here: list[Message], there: list[Message], d: Dialog, offset: float) -> list[Event]:
    events = [Event(m.t, m, m.src != d.our_sbc, False, True) for m in there]
    waiting: dict[tuple, list[Event]] = {}
    for e in events:
        waiting.setdefault(e.message.key, []).append(e)
    for m in here:
        t = m.t + offset
        twins = [e for e in waiting.get(m.key, []) if not e.outside and abs(e.t - t) < SAME]
        if twins:
            min(twins, key=lambda e: abs(e.t - t)).outside = True
        else:
            events.append(Event(t, m, m.src != d.our_outside, True, False))
    return sorted(events, key=lambda e: e.t)


def _digits(number: str) -> str:
    return re.sub(r"\D", "", number)[-10:]


def _join_legs(dialogs: list[Dialog]) -> list[Call]:
    """The SBC ends one call and starts another with its own Call-ID. Same caller, seconds apart."""
    dialogs.sort(key=lambda d: d.events[0].t)
    partner: dict[str, Dialog] = {}
    for first in dialogs:
        if not first.invite or not first.invite.inbound or first.call_id in partner:
            continue
        caller = _digits(first.invite.message.number("from"))
        fits = [d for d in dialogs if d is not first and d.invite and not d.invite.inbound and d.call_id not in partner
                and -0.5 <= d.invite.t - first.invite.t <= LEG_GAP
                and caller and caller == _digits(d.invite.message.number("from"))]
        if fits:
            best = min(fits, key=lambda d: abs(d.invite.t - first.invite.t))
            partner[first.call_id], partner[best.call_id] = best, first
    calls, done = [], set()
    for d in dialogs:
        if d.call_id in done:
            continue
        other = partner.get(d.call_id)
        done.add(d.call_id)
        if other:
            done.add(other.call_id)
            if other.at_outside and not d.at_outside:
                d, other = other, d
        calls.append(Call(d, other))
    return calls


def audio(scene: Scene, d: Dialog, start: float, end: float) -> dict[str, dict[str, list[Stream]]]:
    """Audio streams of a dialog by direction and capture point, found through the ports in its SDP."""
    ports = {e.message.media[1] for e in d.events if not e.inbound and e.message.media}
    out: dict[str, dict[str, list[Stream]]] = {"in": {}, "out": {}}
    points = (("outside", scene.outside if d.at_outside else None, d.our_outside, scene.offset),
              ("sbc", scene.sbc if d.at_sbc else None, d.our_sbc, 0.0))
    for name, view, our, shift in points:
        if not view:
            continue
        near = [s for s in view.streams if s.times[0] + shift < end + 2 and s.times[-1] + shift > start - 2]
        if not near:
            continue  # a capture filtered to SIP says nothing about sound
        # Media can leave by another of our addresses than SIP, so the far end is enough to tell them apart.
        out["in"][name] = [s for s in near if s.dport in ports and (s.dst == our or is_private(s.dst))]
        out["out"][name] = [s for s in near if s.sport in ports and (s.src == our or is_private(s.src))]
    return out
