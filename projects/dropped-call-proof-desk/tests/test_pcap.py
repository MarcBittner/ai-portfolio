import struct

import pytest

from callproof.capture import read_view
from callproof.pcap import CaptureError, Skipped, Writer, read_packets


def ng(frames, tsresol=6):
    def block(kind, body):
        body += b"\0" * (-len(body) % 4)
        size = struct.pack("<I", len(body) + 12)
        return struct.pack("<I", kind) + size + body + size

    out = block(0x0A0D0D0A, struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1))
    out += block(1, struct.pack("<HHI", 1, 0, 0) + struct.pack("<HHB3x", 9, 1, tsresol) + struct.pack("<HH", 0, 0))
    for t, frame in frames:
        ticks = round(t * 10**tsresol)
        out += block(6, struct.pack("<IIIII", 0, ticks >> 32, ticks & 0xFFFFFFFF, len(frame), len(frame)) + frame)
    return out


def frame(data=b"hello", **change):
    w = Writer()
    w.add(5.25, "10.0.0.1", 1111, "192.0.2.9", 2222, data)
    return w.records[0][1][8:]


def test_classic_capture_round_trip_keeps_the_wire_length():
    w = Writer()
    w.add(5.25, "10.0.0.1", 1111, "192.0.2.9", 2222, b"abc", 172)
    assert list(read_packets(w.bytes())) == [(5.25, "10.0.0.1", 1111, "192.0.2.9", 2222, b"abc", 172)]


@pytest.mark.parametrize("tsresol", [6, 9])
def test_pcapng_as_wireshark_saves_it(tsresol):
    (packet,) = read_packets(ng([(5.25, frame())], tsresol))
    assert packet.t == 5.25 and packet.data == b"hello"


def test_vlan_tag_and_tcp():
    plain = frame()
    tagged = plain[:12] + b"\x81\x00\x00\x07" + plain[12:]
    tcp = bytearray(plain)
    tcp[23] = 6
    skipped = Skipped()
    assert [p.data for p in read_packets(ng([(1, tagged), (2, bytes(tcp))]), skipped)] == [b"hello"]
    assert skipped == {"TCP": 1}


def test_split_invite_is_put_together_in_any_order():
    whole = frame(b"x" * 1600)
    ip, udp = bytearray(whole[14:34]), whole[34:]
    def piece(data, offset, more):
        head = bytearray(ip)
        struct.pack_into(">HHH", head, 2, 20 + len(data), 77, offset // 8 | (0x2000 if more else 0))
        return whole[:14] + bytes(head) + data
    first, last = piece(udp[:800], 0, True), piece(udp[800:], 800, False)
    for order in ((first, last), (last, first)):
        (packet,) = read_packets(ng([(1, order[0]), (2, order[1])]))
        assert packet.data == b"x" * 1600


@pytest.mark.parametrize("raw", [b"", b"not a capture", b"\x1f\x8b123456", b"\xd4\xc3\xb2\xa1",
                                 b"\xd4\xc3\xb2\xa1" + b"\0" * 20 + b"\xff" * 16,
                                 b"\x0a\x0d\x0d\x0a" + b"\0" * 8])
def test_wrong_files_say_so_in_words(raw):
    with pytest.raises(CaptureError):
        list(read_packets(raw))


def test_every_cut_of_a_good_file_is_survived():
    w = Writer()
    w.add(1, "10.0.0.1", 5060, "192.0.2.9", 5060, b"BYE sip:x SIP/2.0\r\nCall-ID: 1\r\nCSeq: 1 BYE\r\n\r\n")
    for raw in (w.bytes(), ng([(1, frame())])):
        for end in range(len(raw)):
            try:
                read_view(raw[:end])
            except CaptureError:
                pass
