"""Captures typed out by hand for the tests. Nothing here uses the simulator."""

import struct

from callproof.pcap import Writer

CARRIER, CARRIER_MEDIA = "198.51.100.20", "198.51.100.40"
PUBLIC, SBC = "203.0.113.10", "10.20.0.5"
CLOUD = "192.0.2.30"
T0 = 1_800_000_000.0


def sip(start: str, cseq: str, call_id="a1@carrier", branch="z9hG4bK1", extra=(), sdp="", contact="") -> bytes:
    lines = [start, f"Via: SIP/2.0/UDP x;branch={branch}", "From: <sip:+15550100111@carrier>;tag=1",
             "To: <sip:+15550109000@us>;tag=2", f"Call-ID: {call_id}", f"CSeq: {cseq}", *extra]
    if contact:
        lines.append(f"Contact: <sip:trunk@{contact}:5060>")
    body = f"v=0\r\nc=IN IP4 {sdp.split(':')[0]}\r\nm=audio {sdp.split(':')[1]} RTP/AVP 0\r\n" if sdp else ""
    return ("\r\n".join([*lines, f"Content-Length: {len(body)}", "", ""]) + body).encode()


class Pair:
    """Two capture points. The outside clock runs `skew` seconds ahead; each hop takes time."""

    def __init__(self, skew=0.0, carrier_ip=CARRIER):
        self.outside, self.sbc, self.skew, self.ip = Writer(), Writer(), skew, carrier_ip

    def came(self, t, data, points="os", src=None, sport=5060, dport=5060, size=None):
        src = src or self.ip
        if "o" in points:
            self.outside.add(T0 + t + self.skew, src, sport, PUBLIC, dport, data, size)
        if "s" in points:
            self.sbc.add(T0 + t + 0.002, src, sport, SBC, dport, data, size)

    def went(self, t, data, points="os", dst=None, sport=5060, dport=5060, size=None):
        dst = dst or self.ip
        if "s" in points:
            self.sbc.add(T0 + t, SBC, sport, dst, dport, data, size)
        if "o" in points:
            self.outside.add(T0 + t + 0.002 + self.skew, PUBLIC, sport, dst, dport, data, size)

    def answer(self, contact=PUBLIC, sdp=f"{PUBLIC}:16400", ack="os", extra=()):
        self.came(0, sip("INVITE sip:x SIP/2.0", "1 INVITE", sdp=f"{CARRIER_MEDIA}:30000", contact=CARRIER, extra=extra))
        ok = sip("SIP/2.0 200 OK", "1 INVITE", sdp=sdp, contact=contact, extra=extra)
        self.went(2, ok)
        if ack:
            self.came(2.04, sip("ACK sip:x SIP/2.0", "1 ACK", branch="z9hG4bK2"), ack)
        return ok

    def audio(self, start, count, way, points="os", lose=(), lose_at="os", port=16400):
        for n in range(count):
            data = struct.pack(">BBHII", 0x80, 0, n & 0xFFFF, n * 160, 7 if way == "in" else 8)
            seen = "".join(p for p in points if not (n in lose and p in lose_at))
            if way == "in":
                self.came(start + n * 0.02, data, seen, CARRIER_MEDIA, 30000, port, 172)
            else:
                self.went(start + n * 0.02, data, seen, CARRIER_MEDIA, port, 30000, 172)

    def bye_from_carrier(self, t, points="os", reason="", src=None):
        extra = [f"Reason: {reason}"] if reason else []
        self.came(t, sip("BYE sip:x SIP/2.0", "2 BYE", branch="z9hG4bK9", extra=extra), points, src)

    def bye_from_us(self, t, reason=""):
        extra = [f"Reason: {reason}"] if reason else []
        self.went(t, sip("BYE sip:x SIP/2.0", "9 BYE", branch="z9hG4bK8", extra=extra))
