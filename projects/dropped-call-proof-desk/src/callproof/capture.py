"""One capture point: its SIP messages, its audio streams, and how its clock compares with the other point."""

import struct
from dataclasses import dataclass, field

from .pcap import Skipped, read_packets
from .sip import Message, parse

CLOCK = {0: 8000, 3: 8000, 4: 8000, 8: 8000, 9: 8000, 18: 8000}


@dataclass
class Stream:
    src: str
    sport: int
    dst: str
    dport: int
    ssrc: int
    kind: int
    seqs: list[int] = field(default_factory=list, repr=False)
    times: list[float] = field(default_factory=list, repr=False)
    jitter: float = 0.0
    _transit: float | None = None

    def add(self, t: float, seq: int, stamp: int) -> None:
        if self.seqs:
            last = self.seqs[-1]
            seq = last + ((seq - last + 0x8000) & 0xFFFF) - 0x8000
        rate = CLOCK.get(self.kind)
        if rate:
            transit = t * rate - stamp
            if self._transit is not None:
                self.jitter += (abs(transit - self._transit) - self.jitter) / 16  # RFC 3550, 6.4.1
            self._transit = transit
        self.seqs.append(seq)
        self.times.append(t)

    @property
    def received(self) -> int:
        return len(set(self.seqs))

    @property
    def expected(self) -> int:
        return max(self.seqs) - min(self.seqs) + 1

    @property
    def jitter_ms(self) -> float:
        return self.jitter / CLOCK.get(self.kind, 8000) * 1000


@dataclass
class View:
    messages: list[Message]
    streams: list[Stream]
    skipped: dict[str, int]
    first: float = 0.0
    last: float = 0.0
    packets: int = 0


def read_view(raw: bytes) -> View:
    skipped = Skipped()
    messages: list[Message] = []
    streams: dict[tuple, Stream] = {}
    first = last = 0.0
    packets = 0
    for p in read_packets(raw, skipped):
        packets += 1
        first = p.t if packets == 1 else min(first, p.t)
        last = max(last, p.t)
        data = p.data
        if len(data) >= 12 and data[0] >> 6 == 2:
            kind = data[1] & 0x7F
            if 64 <= kind <= 95:  # RTCP shares the port range
                continue
            seq, stamp, ssrc = struct.unpack_from(">HII", data, 2)
            key = (p.src, p.sport, p.dst, p.dport, ssrc)
            stream = streams.get(key)
            if stream is None:
                stream = streams[key] = Stream(p.src, p.sport, p.dst, p.dport, ssrc, kind)
            stream.add(p.t, seq, stamp)
        else:
            message = parse(p.t, p.src, p.sport, p.dst, p.dport, data)
            if message:
                messages.append(message)
    messages.sort(key=lambda m: m.t)
    return View(messages, [s for s in streams.values() if len(s.seqs) >= 10], dict(skipped), first, last, packets)


def clock_offset(outside: View, sbc: View) -> tuple[float, bool]:
    """Seconds to add to an outside time to get the SBC time, and whether both directions were measured.

    The quickest packet in each direction bounds the offset from one side. Half the sum cancels the
    travel time, as in NTP."""
    ours = {}
    for m in sbc.messages:
        ours.setdefault((m.call_id, m.key), m)
    inbound, outbound = [], []
    seen = set()
    for m in outside.messages:
        key = (m.call_id, m.key)
        other = ours.get(key)
        if other is None or key in seen:
            continue
        seen.add(key)
        if other.src == m.src:
            inbound.append(other.t - m.t)
        else:
            outbound.append(other.t - m.t)
    for here in outside.streams:
        for there in sbc.streams:
            if here.ssrc == there.ssrc and here.seqs[0] & 0xFFFF == there.seqs[0] & 0xFFFF:
                (inbound if here.src == there.src else outbound).append(there.times[0] - here.times[0])
    if inbound and outbound:
        return (min(inbound) + max(outbound)) / 2, True
    if inbound or outbound:
        return min(inbound) if inbound else max(outbound), False
    return 0.0, False
