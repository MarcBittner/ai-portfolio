"""Read and write packet captures: classic pcap and pcapng, IPv4, UDP."""

import socket
import struct
from collections.abc import Iterator
from typing import NamedTuple

MAX_PACKETS = 200_000
MAX_RECORD = 262_144


class CaptureError(ValueError):
    """The file cannot be read as a capture; the text is shown to the visitor."""


class Packet(NamedTuple):
    t: float
    src: str
    sport: int
    dst: str
    dport: int
    data: bytes
    size: int  # UDP payload length on the wire, also when the capture cut it short


class Skipped(dict):
    """Counts of frames that were not read, by reason."""

    def add(self, reason: str) -> None:
        self[reason] = self.get(reason, 0) + 1


def _classic(raw: bytes) -> Iterator[tuple[float, int, bytes]]:
    magic = raw[:4]
    kinds = {
        b"\xd4\xc3\xb2\xa1": ("<", 1e6), b"\xa1\xb2\xc3\xd4": (">", 1e6),
        b"\x4d\x3c\xb2\xa1": ("<", 1e9), b"\xa1\xb2\x3c\x4d": (">", 1e9),
    }
    order, scale = kinds[magic]
    if len(raw) < 24:
        raise CaptureError("The capture stops inside its file header.")
    link = struct.unpack_from(order + "I", raw, 20)[0] & 0xFFFF
    head, at, end = struct.Struct(order + "IIII"), 24, len(raw)
    while at + 16 <= end:
        sec, frac, kept, _ = head.unpack_from(raw, at)
        if kept > MAX_RECORD:
            raise CaptureError("The capture is damaged: a packet claims an impossible length.")
        at += 16
        if at + kept > end:
            return  # cut off while it was being written; what came before is good
        yield sec + frac / scale, link, raw[at : at + kept]
        at += kept


def _ng(raw: bytes) -> Iterator[tuple[float, int, bytes]]:
    at, end, order = 0, len(raw), "<"
    links: list[tuple[int, float]] = []
    while at + 12 <= end:
        kind = struct.unpack_from(order + "I", raw, at)[0]
        if kind == 0x0A0D0D0A:
            order = "<" if raw[at + 8 : at + 12] == b"\x4d\x3c\x2b\x1a" else ">"
            links = []
        size = struct.unpack_from(order + "I", raw, at + 4)[0]
        if size < 12 or size % 4:
            raise CaptureError("The capture is damaged: a block has an impossible length.")
        if at + size > end:
            return
        body = raw[at + 8 : at + size - 4]
        if kind == 1 and len(body) >= 8:
            links.append((struct.unpack_from(order + "H", body)[0], _resolution(body[8:], order)))
        elif kind == 6 and len(body) >= 20:
            iface, high, low, kept, _ = struct.unpack_from(order + "IIIII", body)
            if iface >= len(links) or kept > MAX_RECORD:
                raise CaptureError("The capture is damaged: a packet names an interface that is not in the file.")
            link, unit = links[iface]
            yield ((high << 32) | low) * unit, link, body[20 : 20 + kept]
        at += size


def _resolution(options: bytes, order: str) -> float:
    at = 0
    while at + 4 <= len(options):
        code, size = struct.unpack_from(order + "HH", options, at)
        if code == 0:
            break
        if code == 9 and size == 1 and at + 4 < len(options):
            value = options[at + 4]
            return 2.0 ** -(value & 0x7F) if value & 0x80 else 10.0**-value
        at += 4 + (size + 3) // 4 * 4
    return 1e-6


def _ip_offset(link: int, frame: bytes) -> int | None:
    if link == 1:
        at = 12
        while frame[at : at + 2] in (b"\x81\x00", b"\x88\xa8"):
            at += 4
        return at + 2 if frame[at : at + 2] == b"\x08\x00" else None
    if link == 113:
        return 16 if frame[14:16] == b"\x08\x00" else None
    if link == 276:
        return 20 if frame[:2] == b"\x08\x00" else None
    if link in (12, 101, 228):
        return 0
    if link in (0, 108):
        return 4
    raise CaptureError(f"This capture has link type {link}. Ethernet, Linux cooked and raw IP captures can be read.")


def read_packets(raw: bytes, skipped: Skipped | None = None) -> Iterator[Packet]:
    skipped = skipped if skipped is not None else Skipped()
    magic = raw[:4]
    if magic == b"\x0a\x0d\x0d\x0a":
        frames = _ng(raw)
    elif magic in (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d"):
        frames = _classic(raw)
    elif magic[:2] == b"\x1f\x8b":
        raise CaptureError("This capture is compressed. Unpack it first, then load the .pcap file.")
    else:
        raise CaptureError("This is not a packet capture. Save it from Wireshark or tcpdump as .pcap or .pcapng.")
    names: dict[bytes, str] = {}
    parts: dict[tuple, dict] = {}
    for count, (t, link, frame) in enumerate(frames, 1):
        if count > MAX_PACKETS:
            raise CaptureError(f"The capture holds more than {MAX_PACKETS:,} packets. Save only the calls you need.")
        at = _ip_offset(link, frame)
        if at is None or len(frame) < at + 20 or frame[at] >> 4 != 4:
            skipped.add("not IPv4")
            continue
        protocol = frame[at + 9]
        if protocol != 17:
            skipped.add("TCP" if protocol == 6 else "not UDP")
            continue
        body = at + (frame[at] & 15) * 4
        total, ident, frag = struct.unpack_from(">HHH", frame, at + 2)
        a, b = frame[at + 12 : at + 16], frame[at + 16 : at + 20]
        data = frame[body : at + total] if total else frame[body:]
        if frag & 0x3FFF:
            whole = _reassemble(parts, (a, b, ident), frag, data)
            if whole is None:
                continue
            data = whole
        if len(data) < 8:
            skipped.add("cut short")
            continue
        sport, dport, size = struct.unpack_from(">HHH", data)
        src = names.get(a) or names.setdefault(a, socket.inet_ntoa(a))
        dst = names.get(b) or names.setdefault(b, socket.inet_ntoa(b))
        yield Packet(t, src, sport, dst, dport, data[8:], max(size - 8, 0))


def _reassemble(parts: dict, key: tuple, frag: int, data: bytes) -> bytes | None:
    """A long INVITE is often split by IP; hand it on once all its pieces are here."""
    if len(parts) > 1000:
        parts.clear()
    entry = parts.setdefault(key, {"at": {}, "end": None})
    offset = (frag & 0x1FFF) * 8
    entry["at"][offset] = data
    if not frag & 0x2000:
        entry["end"] = offset + len(data)
    if entry["end"] is None:
        return None
    whole = b""
    while len(whole) < entry["end"]:
        piece = entry["at"].get(len(whole))
        if not piece:
            return None
        whole += piece
    del parts[key]
    return whole


class Writer:
    """Write a classic pcap with Ethernet frames that Wireshark opens."""

    def __init__(self) -> None:
        self.records: list[tuple[float, bytes]] = []
        self._heads: dict[tuple, bytes] = {}

    def add(self, t: float, src: str, sport: int, dst: str, dport: int, data: bytes, size: int | None = None) -> None:
        size = len(data) if size is None else size
        key = (src, sport, dst, dport, size)
        head = self._heads.get(key)
        if head is None:
            ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 28 + size, 0, 0x4000, 64, 17, 0, _octets(src), _octets(dst))
            total = sum(struct.unpack(">10H", ip))
            total = (total & 0xFFFF) + (total >> 16)
            total = ~((total & 0xFFFF) + (total >> 16)) & 0xFFFF
            ethernet = b"\x02\x00" + _octets(dst) + b"\x02\x00" + _octets(src) + b"\x08\x00"
            head = ethernet + ip[:10] + struct.pack(">H", total) + ip[12:]
            head += struct.pack(">HHHH", sport, dport, 8 + size, 0)
            self._heads[key] = head
        self.records.append((t, struct.pack("<II", 42 + len(data), 42 + size) + head + data))

    def bytes(self) -> bytes:
        out = [struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)]
        for t, record in sorted(self.records, key=lambda r: r[0]):
            micros = round(t * 1e6)
            out.append(struct.pack("<II", micros // 1_000_000, micros % 1_000_000) + record)
        return b"".join(out)


def _octets(address: str) -> bytes:
    return bytes(int(part) for part in address.split("."))
