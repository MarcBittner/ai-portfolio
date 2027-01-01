"""A recording is a stream of CCSDS Space Packets (telemetry, with a secondary header).

Data field, big endian: 8 octets time of the record in microseconds, 1 octet kind,
8 octets value. Each APID is one source and keeps its own 14 bit sequence count.
"""

import struct
from dataclasses import dataclass

from spacepackets.ccsds.spacepacket import PacketType, SequenceFlags, SpacePacketHeader

A_SENDS, B_SENDS, B_HEARD, VALVE, BENCH = 0x0A1, 0x0B1, 0x0B0, 0x0C0, 0x0F0
SOURCES = {
    A_SENDS: "computer A's own log",
    B_SENDS: "computer B's own log",
    B_HEARD: "computer B's receive log",
    VALVE: "the valve's own log",
    BENCH: "the bench's log",
}
# Kinds written by the bench.
RUN_BUILD, RUN_RELEASED, RUN_BENCH_NO, CUT_LOGGED, POWER_GONE, LINE_OPEN, CLOCK_CHECK, SPAN_END = range(16, 24)
WRAP = 1 << 14
_DATA = struct.Struct(">QBq")


@dataclass(frozen=True)
class Record:
    apid: int
    count: int
    time_us: int
    kind: int
    value: int


def pack(record: Record) -> bytes:
    header = SpacePacketHeader(
        packet_type=PacketType.TM,
        apid=record.apid,
        seq_count=record.count,
        data_len=_DATA.size - 1,
        sec_header_flag=True,
        seq_flags=SequenceFlags.UNSEGMENTED,
    )
    return bytes(header.pack()) + _DATA.pack(record.time_us, record.kind, record.value)


def read(raw: bytes) -> list[Record]:
    records, at = [], 0
    while at < len(raw):
        header = SpacePacketHeader.unpack(raw[at : at + 6])
        end = at + 6 + header.data_len + 1
        if header.data_len != _DATA.size - 1 or end > len(raw):
            raise ValueError("not a recording of this bench")
        time_us, kind, value = _DATA.unpack(raw[at + 6 : end])
        records.append(Record(header.apid, header.seq_count, time_us, kind, value))
        at = end
    return records


def missing(records: list[Record]) -> dict[int, list[tuple[int, int, int]]]:
    """Per source: (first missing count, last missing count, how many)."""
    last, gaps = {}, {}
    for r in records:
        if r.apid in last:
            lost = (r.count - last[r.apid] - 1) % WRAP
            if lost:
                gaps.setdefault(r.apid, []).append(((last[r.apid] + 1) % WRAP, (r.count - 1) % WRAP, lost))
        last[r.apid] = r.count
    return gaps
