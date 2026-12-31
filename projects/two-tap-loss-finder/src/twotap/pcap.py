"""Classic libpcap with raw IPv4/TCP packets, so every capture also opens in Wireshark."""
import socket
import struct
from dataclasses import dataclass

MAGIC, LINKTYPE_RAW = 0xA1B2C3D4, 101


@dataclass(frozen=True)
class Packet:
    t: float
    src: str
    dst: str
    sport: int
    dport: int
    ident: int
    seq: int
    ack: int
    size: int  # TCP payload bytes

    @property
    def key(self):
        return (self.src, self.dst, self.sport, self.dport, self.ident, self.seq)


def _checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\0"
    total = sum(struct.unpack(f"!{len(data) // 2}H", data))
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)
    return ~total & 0xFFFF


def _frame(p: Packet) -> bytes:
    src, dst = socket.inet_aton(p.src), socket.inet_aton(p.dst)
    tcp = struct.pack("!HHIIBBHHH", p.sport, p.dport, p.seq, p.ack, 0x50, 0x18 if p.size else 0x10, 64240, 0, 0) + bytes(p.size)
    csum = _checksum(src + dst + struct.pack("!BBH", 0, 6, len(tcp)) + tcp)
    tcp = tcp[:16] + struct.pack("!H", csum) + tcp[18:]
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(tcp), p.ident & 0xFFFF, 0x4000, 62, 6, 0, src, dst)
    return ip[:10] + struct.pack("!H", _checksum(ip)) + ip[12:] + tcp


def write(packets: list[Packet]) -> bytes:
    out = [struct.pack("<IHHiIII", MAGIC, 2, 4, 0, 0, 65535, LINKTYPE_RAW)]
    for p in sorted(packets, key=lambda p: p.t):
        frame = _frame(p)
        sec, usec = divmod(round(p.t * 1_000_000), 1_000_000)
        out.append(struct.pack("<IIII", sec, usec, len(frame), len(frame)) + frame)
    return b"".join(out)


def read(data: bytes) -> list[Packet]:
    if len(data) < 24 or struct.unpack_from("<I", data)[0] != MAGIC or struct.unpack_from("<I", data, 20)[0] != LINKTYPE_RAW:
        raise ValueError("not a little-endian raw IPv4 pcap file")
    packets, at = [], 24
    while at + 16 <= len(data):
        sec, usec, length, _ = struct.unpack_from("<IIII", data, at)
        frame = data[at + 16 : at + 16 + length]
        at += 16 + length
        if len(frame) != length or length < 40 or frame[0] >> 4 != 4 or frame[9] != 6:
            raise ValueError("truncated or non-TCP packet")
        ihl = (frame[0] & 15) * 4
        sport, dport, seq, ack, off = struct.unpack_from("!HHIIB", frame, ihl)
        total, ident = struct.unpack_from("!HH", frame, 2)
        packets.append(Packet(sec + usec / 1e6, socket.inet_ntoa(frame[12:16]), socket.inet_ntoa(frame[16:20]),
                              sport, dport, ident, seq, ack, total - ihl - (off >> 4) * 4))
    return packets
