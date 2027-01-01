"""The recording read back octet by octet against the Space Packet layout, without the library."""

from benchreplay import prepared
from benchreplay import recording as rec


def test_every_packet_octet_by_octet():
    raw = prepared.recording_of("sat-0214")
    at, previous, seen = 0, {}, set()
    while at < len(raw):
        first = int.from_bytes(raw[at : at + 2], "big")
        second = int.from_bytes(raw[at + 2 : at + 4], "big")
        length = int.from_bytes(raw[at + 4 : at + 6], "big")
        assert first >> 13 == 0  # version
        assert (first >> 12) & 1 == 0  # telemetry
        assert (first >> 11) & 1 == 1  # secondary header present
        apid = first & 0x7FF
        assert second >> 14 == 0b11  # not segmented
        count = second & 0x3FFF
        if apid in previous:
            assert count == (previous[apid] + 1) % 16384
        previous[apid] = count
        seen.add(apid)
        assert length == 16  # number of data octets minus one
        at += 6 + length + 1
    assert at == len(raw)
    assert seen == set(rec.SOURCES)
