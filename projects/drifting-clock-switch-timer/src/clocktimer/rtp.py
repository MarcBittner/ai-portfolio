"""RTP packets for uncompressed video, with the payload header layout of RFC 4175.

The side data packet that carries the time code uses a short form of this demo's own.
"""

import struct
from dataclasses import dataclass

from . import picture

PGROUP = 4  # bytes for two pixels of 8 bit 4:2:2
LINES_PER_PACKET = 6
VIDEO_TYPE, SIDE_TYPE = 96, 100
SSRC = 0x1234ABCD


@dataclass
class Video:
    stamp: int
    data: bytes


def _header(payload_type: int, marker: bool, seq: int, stamp: int) -> bytes:
    return struct.pack("!BBHII", 0x80, payload_type | (0x80 if marker else 0), seq & 0xFFFF,
                       stamp & 0xFFFFFFFF, SSRC)


def video_packets(frame: bytes, stamp: int, seq: int) -> list[bytes]:
    packets = []
    for top in range(0, picture.HEIGHT, LINES_PER_PACKET):
        lines = range(top, min(top + LINES_PER_PACKET, picture.HEIGHT))
        last = lines[-1] == picture.HEIGHT - 1
        number = seq + len(packets)
        heads = b"".join(
            struct.pack("!HHH", picture.LINE, y, 0x8000 if y != lines[-1] else 0) for y in lines
        )
        body = frame[lines[0] * picture.LINE : (lines[-1] + 1) * picture.LINE]
        packets.append(
            _header(VIDEO_TYPE, last, number, stamp) + struct.pack("!H", (number >> 16) & 0xFFFF)
            + heads + body
        )
    return packets


def read_video(packets: list[bytes]) -> Video:
    frame = bytearray(picture.LINE * picture.HEIGHT)
    stamp = struct.unpack_from("!I", packets[0], 4)[0]
    for packet in packets:
        if struct.unpack_from("!I", packet, 4)[0] != stamp:
            raise ValueError("all packets of one picture carry the same stamp")
        at, heads, more = 14, [], True
        while more:
            length, line, offset = struct.unpack_from("!HHH", packet, at)
            heads.append((length, line & 0x7FFF, offset & 0x7FFF))
            more = bool(offset & 0x8000)
            at += 6
        for length, line, offset in heads:
            start = line * picture.LINE + offset // 2 * PGROUP
            frame[start : start + length] = packet[at : at + length]
            at += length
    return Video(stamp, bytes(frame))


def side_packet(code: bytes, stamp: int, seq: int) -> bytes:
    return _header(SIDE_TYPE, True, seq, stamp) + code


def read_side(packet: bytes) -> tuple[int, bytes]:
    return struct.unpack_from("!I", packet, 4)[0], packet[12:]


def unwrap(stamp: int, near: int) -> int:
    """The full tick count closest to `near` whose low 32 bits are `stamp`."""
    return near + ((stamp - near + 2**31) % 2**32) - 2**31
