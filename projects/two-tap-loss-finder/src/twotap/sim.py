"""Invented remote desktop traffic, captured at the data center edge and at the office edge."""
import random
from dataclasses import dataclass

from .pcap import Packet

SERVER, CLIENT, SPORT, DPORT = "10.20.0.15", "192.168.40.23", 3389, 51514
SECONDS, START, MSS, CLAMPED = 120, 1_800_000_000, 1460, 1360
BASE_DELAY = 0.011


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    ticket: str
    tenant: str
    carrier: str
    fault: str


CASES = [
    Case("freeze", "Desktops freeze for a few seconds", "“Screens lock up every minute or so, then jump.”",
         "Harbor Dental (made up)", "Carrier A", "loss"),
    Case("hang", "Opening files hangs, ping is fine", "“Ping works, small things work, but a large window never paints.”",
         "Northside Freight (made up)", "Carrier B over VPN", "mtu"),
    Case("choppy", "Choppy every morning", "“Typing lags badly from about one minute in.”",
         "Cedar Legal (made up)", "Carrier A", "queue"),
    Case("slow", "“The network is slow” again", "“Everything takes two seconds to respond.”",
         "Pinewood Clinic (made up)", "Carrier B", "server"),
    Case("fine", "Health check, no complaint", "Routine capture after a maintenance window.",
         "Lakeview Studio (made up)", "Carrier A", "none"),
]
BY_ID = {c.id: c for c in CASES}


def captures(case: Case, fixed: bool = False) -> tuple[list[Packet], list[Packet]]:
    """(data center capture, office capture). `fixed` replays the same minute with the proposed change in place."""
    rng = random.Random(case.id)
    dc: list[Packet] = []
    office: list[Packet] = []
    fault = case.fault if not (fixed and case.fault in ("loss", "mtu", "queue", "server")) else "none"
    mss = CLAMPED if (fixed and case.fault == "mtu") else MSS
    ident, sseq, cseq = 0, 1000, 5000

    def delay(t: float) -> float:
        d = BASE_DELAY + rng.random() * 0.002
        if fault == "queue" and 55 <= t - START <= 100:
            d += 0.18 + rng.random() * 0.09
        return d

    def lost(t: float, size: int) -> bool:
        s = t - START
        if fault == "loss":
            return any(a <= s <= a + 6 for a in (18, 61, 97)) and rng.random() < 0.22
        if fault == "mtu":
            return size > 1400
        return False

    def down(t: float, size: int, seq: int, ack: int):
        nonlocal ident
        for attempt in range(4):
            ident += 1
            p = Packet(t, SERVER, CLIENT, SPORT, DPORT, ident, seq, ack, size)
            dc.append(p)
            if not lost(t, size):
                office.append(Packet(t + delay(t), *(p.src, p.dst, p.sport, p.dport, p.ident, p.seq, p.ack, p.size)))
                return
            t += 0.3 * 2**attempt

    for i in range(SECONDS * 4):
        t = START + i / 4 + rng.random() * 0.02
        ident += 1
        req = Packet(t, CLIENT, SERVER, DPORT, SPORT, ident, cseq, sseq, 120)
        office.append(req)
        dc.append(Packet(t + delay(t), req.src, req.dst, req.sport, req.dport, req.ident, req.seq, req.ack, req.size))
        cseq += 120
        think = 0.012 + rng.random() * 0.006
        if fault == "server":
            think += 1.4 + rng.random() * 0.9
        reply_at = dc[-1].t + think
        sizes = [300, mss, mss] if i % 6 == 0 else [300, 620]
        for n, size in enumerate(sizes):
            down(reply_at + n * 0.001, size, sseq, cseq)
            sseq += size
    return dc, office
