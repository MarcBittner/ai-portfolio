"""The system under test: a telecommand parser for a fictional spacecraft, in four releases.

Frame: sync(2) flags(1) apid(1) seq(2) length(2) body(length) tag(4) crc16(2).
The defects are planted on purpose and exist only in this simulation.
"""

from __future__ import annotations

import binascii
import hashlib
import hmac
from dataclasses import dataclass, field

SYNC = b"\x1a\xcf"
KEY = b"test-bench-key-not-flight"
SEGMENTED = 0x01
MAINTENANCE = 0x02

NOOP, SET_MODE, LOAD_TABLE, ARM, FIRE = 0x01, 0x02, 0x03, 0x10, 0x11
OPCODES = {NOOP: "NOOP", SET_MODE: "SET_MODE", LOAD_TABLE: "LOAD_TABLE", ARM: "ARM_THRUSTER", FIRE: "FIRE_THRUSTER"}
MODES = ("SAFE", "SUN_POINT", "NADIR", "SLEW")
TABLE_SIZE = 32
REASSEMBLY_SIZE = 64

DEFECTS = {
    "length-overread": ("Out-of-bounds read: the declared length is trusted", "high", "Execution",
                        "Reject a frame whose declared length differs from the bytes received."),
    "mode-index": ("Out-of-bounds read: attitude mode index is not checked", "medium", "Impact",
                   "Reject a mode index outside the mode table."),
    "table-overflow": ("Out-of-bounds write: table load can run past the table", "critical", "Persistence",
                       "Check offset + count against the table size before writing."),
    "auth-bypass": ("Maintenance flag skips command authentication", "critical", "Initial Access",
                    "Verify the tag on every frame; remove the maintenance exception."),
    "replay": ("An old signed command is accepted again", "high", "Execution",
               "Require a sequence number higher than the last accepted one."),
    "reassembly-overflow": ("Out-of-bounds write: segment reassembly buffer has no cap", "critical", "Execution",
                            "Cap the reassembled length before copying a segment."),
}

RELEASES = {
    "1.0": {"note": "First uplink parser: framing, CRC, command authentication, attitude mode and table load "
                    "commands, segmented uploads.", "defects": set(DEFECTS)},
    "1.1": {"note": "Added bounds checks on the frame length, the mode index and table writes.",
            "defects": {"auth-bypass", "replay", "reassembly-overflow"}},
    "1.2": {"note": "Removed the maintenance exception, added a sequence check and a reassembly cap, "
                    "and refactored command dispatch for the attitude mode handler.", "defects": {"mode-index"}},
    "1.3": {"note": "Restored the mode index check that the dispatch refactor dropped.", "defects": set()},
}


def crc16(data: bytes) -> int:
    return binascii.crc_hqx(data, 0xFFFF)


def tag(data: bytes) -> bytes:
    return hmac.new(KEY, data, hashlib.sha256).digest()[:4]


def encode(flags: int, seq: int, body: bytes, signed: bool = True, apid: int = 7, length: int | None = None) -> bytes:
    n = len(body) if length is None else length
    head = SYNC + bytes([flags & 0xFF, apid & 0xFF]) + (seq & 0xFFFF).to_bytes(2, "big")
    msg = head + (n & 0xFFFF).to_bytes(2, "big") + body
    msg += tag(msg) if signed else b"\x00\x00\x00\x00"
    return msg + crc16(msg).to_bytes(2, "big")


class Fault(Exception):
    def __init__(self, defect: str, detail: str):
        super().__init__(detail)
        self.defect = defect
        self.detail = detail


@dataclass
class Spacecraft:
    release: str
    halt_on_bypass: bool = True
    last_seq: int = -1
    seen: set = field(default_factory=set)
    mode: str = "SAFE"
    armed: bool = False
    reassembly: int = 0
    coverage: set = field(default_factory=set)
    log: list = field(default_factory=list)

    def has(self, defect: str) -> bool:
        return defect in RELEASES[self.release]["defects"]

    def _drop(self, why: str) -> str:
        self.coverage.add("drop:" + why)
        self.log.append("dropped: " + why)
        return why

    def receive(self, raw: bytes) -> str:
        """Process one frame. Raises Fault when a memory or security invariant is broken."""
        if len(raw) < 14 or raw[:2] != SYNC:
            return self._drop("not a frame")
        if crc16(raw[:-2]) != int.from_bytes(raw[-2:], "big"):
            return self._drop("bad checksum")
        flags, seq = raw[2], int.from_bytes(raw[4:6], "big")
        length = int.from_bytes(raw[6:8], "big")
        received = raw[8:-6]
        if length != len(received):
            if self.has("length-overread") and length > len(received):
                raise Fault("length-overread", f"read {length} bytes from a {len(received)} byte body")
            return self._drop("length mismatch")
        authentic = hmac.compare_digest(tag(raw[:-6]), raw[-6:-2])
        if not authentic:
            if not (flags & MAINTENANCE and self.has("auth-bypass")):
                return self._drop("authentication failed")
            self.coverage.add("maintenance")
        fresh = seq != self.last_seq if self.has("replay") else seq > self.last_seq
        if not fresh:
            return self._drop("stale sequence number")
        if not authentic and self.halt_on_bypass:
            self._run(flags, received)
            raise Fault("auth-bypass", "unauthenticated command was executed")
        if (seq, raw) in self.seen:
            self._run(flags, received)
            raise Fault("replay", f"frame with sequence {seq} was executed a second time")
        self.seen.add((seq, raw))
        self.last_seq = seq
        return self._run(flags, received)

    def _run(self, flags: int, body: bytes) -> str:
        if flags & SEGMENTED:
            return self._segment(body)
        if not body:
            return self._drop("empty body")
        op, args = body[0], body[1:]
        if op not in OPCODES:
            return self._drop("unknown opcode")
        self.coverage.add("op:" + OPCODES[op])
        if op == SET_MODE:
            return self._set_mode(args)
        if op == LOAD_TABLE:
            return self._load_table(args)
        if op == ARM:
            self.armed = True
        if op == FIRE:
            if not self.armed:
                return self._drop("thruster not armed")
            self.coverage.add("thruster:fired")
        self.log.append("executed " + OPCODES[op])
        return "executed"

    def _set_mode(self, args: bytes) -> str:
        if len(args) != 1:
            return self._drop("bad mode arguments")
        if args[0] >= len(MODES):
            if self.has("mode-index"):
                raise Fault("mode-index", f"mode table index {args[0]} of {len(MODES)}")
            return self._drop("mode out of range")
        self.mode = MODES[args[0]]
        self.coverage.add("mode:" + self.mode)
        self.log.append("mode " + self.mode)
        return "executed"

    def _load_table(self, args: bytes) -> str:
        if len(args) < 2:
            return self._drop("short table load")
        offset, count, data = args[0], args[1], args[2:]
        if count != len(data):
            return self._drop("table count mismatch")
        if offset + count > TABLE_SIZE:
            if self.has("table-overflow"):
                raise Fault("table-overflow", f"write of {count} bytes at offset {offset} into {TABLE_SIZE}")
            return self._drop("table write out of range")
        self.coverage.add("table:written")
        self.log.append(f"table write {count}@{offset}")
        return "executed"

    def _segment(self, body: bytes) -> str:
        if len(body) < 2:
            return self._drop("short segment")
        index, data = body[0], body[1:]
        if index == 0:
            self.reassembly = 0
            self.coverage.add("segment:first")
        end = self.reassembly + len(data)
        if end > REASSEMBLY_SIZE:
            if self.has("reassembly-overflow"):
                raise Fault("reassembly-overflow", f"{end} bytes copied into a {REASSEMBLY_SIZE} byte buffer")
            return self._drop("reassembly too large")
        self.reassembly = end
        self.coverage.add(f"segment:fill{end // 16}")
        self.log.append(f"segment {index}, {end} bytes held")
        return "buffered"


def replay(release: str, frames: list[bytes], halt_on_bypass: bool = True) -> dict:
    sc = Spacecraft(release, halt_on_bypass)
    for i, raw in enumerate(frames):
        try:
            sc.receive(raw)
        except Fault as f:
            return {"fault": f.defect, "detail": f.detail, "frame": i + 1, "log": sc.log, "coverage": sc.coverage}
    return {"fault": None, "detail": "", "frame": None, "log": sc.log, "coverage": sc.coverage}
