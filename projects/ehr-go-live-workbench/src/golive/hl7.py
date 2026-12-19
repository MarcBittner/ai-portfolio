"""HL7 v2 parsing, escaping and ACK building. Standard library only."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

DEFAULT_ENC = "^~\\&"


class HL7Error(ValueError):
    def __init__(self, message: str, segment: str = "", field_no: int | None = None, code: str = "100^Segment sequence error^HL70357"):
        super().__init__(message)
        self.segment = segment
        self.field_no = field_no
        self.code = code


def escape(text: str, enc: str = DEFAULT_ENC) -> str:
    comp, rep, esc, sub = enc[0], enc[1], enc[2], enc[3]
    out = []
    for ch in text:
        if ch == esc:
            out.append(f"{esc}E{esc}")
        elif ch == "|":
            out.append(f"{esc}F{esc}")
        elif ch == comp:
            out.append(f"{esc}S{esc}")
        elif ch == sub:
            out.append(f"{esc}T{esc}")
        elif ch == rep:
            out.append(f"{esc}R{esc}")
        elif ch == "\n":
            out.append(f"{esc}.br{esc}")
        else:
            out.append(ch)
    return "".join(out)


def unescape(text: str, enc: str = DEFAULT_ENC, field_sep: str = "|") -> str:
    comp, rep, esc, sub = enc[0], enc[1], enc[2], enc[3]
    if esc not in text:
        return text
    table = {"F": field_sep, "S": comp, "T": sub, "R": rep, "E": esc}
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch != esc:
            out.append(ch)
            i += 1
            continue
        end = text.find(esc, i + 1)
        if end == -1:
            out.append(text[i:])
            break
        seq = text[i + 1 : end]
        if seq in table:
            out.append(table[seq])
        elif seq == ".br":
            out.append("\n")
        elif re.fullmatch(r"X([0-9A-Fa-f]{2})+", seq):
            out.append(bytes.fromhex(seq[1:]).decode("latin-1"))
        else:
            out.append(text[i : end + 1])
        i = end + 1
    return "".join(out)


@dataclass
class Segment:
    name: str
    parts: list[str]
    enc: str = DEFAULT_ENC
    fs: str = "|"

    def raw(self, n: int) -> str:
        return self.parts[n] if 0 < n < len(self.parts) else ""

    def get(self, n: int, comp: int | None = None, sub: int | None = None, rep: int = 0) -> str:
        value = self.raw(n)
        if self.name == "MSH" and n in (1, 2):
            return value
        reps = value.split(self.enc[1])
        value = reps[rep] if rep < len(reps) else ""
        if comp is not None:
            comps = value.split(self.enc[0])
            value = comps[comp - 1] if comp - 1 < len(comps) else ""
            if sub is not None:
                subs = value.split(self.enc[3])
                value = subs[sub - 1] if sub - 1 < len(subs) else ""
        return unescape(value, self.enc, self.fs)

    def reps(self, n: int) -> list[str]:
        value = self.raw(n)
        return value.split(self.enc[1]) if value else []

    def rep_comp(self, n: int, rep: int, comp: int) -> str:
        return self.get(n, comp=comp, rep=rep)

    def encode(self) -> str:
        if self.name == "MSH":
            return "MSH|" + "|".join(self.parts[2:])
        return "|".join([self.name, *self.parts[1:]])


@dataclass
class Message:
    segments: list[Segment] = field(default_factory=list)
    enc: str = DEFAULT_ENC
    fs: str = "|"

    def seg(self, name: str) -> Segment | None:
        return next((s for s in self.segments if s.name == name), None)

    def segs(self, name: str) -> list[Segment]:
        return [s for s in self.segments if s.name == name]

    @property
    def msh(self) -> Segment:
        return self.segments[0]

    @property
    def type(self) -> str:
        return self.msh.get(9, comp=1)

    @property
    def event(self) -> str:
        return self.msh.get(9, comp=2)

    @property
    def control_id(self) -> str:
        return self.msh.get(10)

    def encode(self) -> str:
        return "\r".join(s.encode() for s in self.segments)


def normalize_newlines(raw: str) -> str:
    return raw.replace("\r\n", "\r").replace("\n", "\r").strip("\r ")


def parse(raw: str) -> Message:
    text = normalize_newlines(raw)
    if not text.startswith("MSH") or len(text) < 8:
        raise HL7Error("message does not start with an MSH segment", "MSH", None, "101^Required field missing^HL70357")
    fs = text[3]
    enc = text[4:8]
    if len(set(enc)) != 4 or fs in enc:
        raise HL7Error("encoding characters in MSH-2 are not four distinct characters", "MSH", 2, "103^Table value not found^HL70357")
    segments: list[Segment] = []
    for line in text.split("\r"):
        if not line:
            continue
        name = line[:3]
        if not re.fullmatch(r"[A-Z][A-Z0-9]{2}", name):
            raise HL7Error(f"segment name {name!r} is not three upper-case characters", name[:3], None, "100^Segment sequence error^HL70357")
        parts = line.split(fs)
        if name == "MSH":
            parts = ["MSH", fs, *parts[1:]]
        segments.append(Segment(name, parts, enc, fs))
    return Message(segments, enc, fs)


def build(segments: list[list[str]], enc: str = DEFAULT_ENC, fs: str = "|") -> str:
    """segments are [name, field1, field2, ...]; for MSH pass fields from MSH-3 on."""
    lines = []
    for seg in segments:
        if seg[0] == "MSH":
            lines.append(fs.join(["MSH", enc, *seg[1:]]))
        else:
            lines.append(fs.join(seg))
    return "\r".join(lines)


def build_ack(msg: Message | None, code: str, errors: list[dict], now: str = "20261221080000", ack_id: str = "") -> str:
    ctrl = msg.control_id if msg else ""
    event = msg.event if msg else ""
    rows = [
        ["MSH", "GOLIVE", "INTERFACE", msg.msh.get(3) if msg else "", msg.msh.get(4) if msg else "", now, "", f"ACK^{event}^ACK", ack_id or f"ACK{ctrl}", "P", "2.5"],
        ["MSA", code, ctrl, "" if code == "AA" else "see ERR"],
    ]
    for err in errors:
        loc = err.get("segment", "")
        if err.get("field"):
            loc = f"{loc}^1^{err['field']}"
        rows.append(["ERR", "", loc, err.get("code", "207^Application internal error^HL70357"), "E", "", "", escape(err.get("message", ""))])
    return build(rows)


REQUIRED = {
    "SIU": {
        "segments": ["SCH", "PID", "AIS|AIP"],
        "fields": [("SCH", 2, "filler appointment id"), ("SCH", 11, "timing quantity"), ("PID", 3, "patient identifier list"), ("PID", 5, "patient name"), ("PID", 7, "date of birth")],
    },
    "ADT": {"segments": ["PID"], "fields": [("PID", 3, "patient identifier list"), ("PID", 5, "patient name"), ("PID", 7, "date of birth")]},
}

SUPPORTED = {"SIU": {"S12", "S14", "S15", "S26"}, "ADT": {"A04", "A08"}}


def validate_structure(msg: Message) -> tuple[str, list[dict]]:
    """Returns (ack code, errors). AR for something we do not handle at all, AE for a handled type with bad content."""
    mtype, event = msg.type, msg.event
    if mtype not in SUPPORTED or event not in SUPPORTED[mtype]:
        return "AR", [{"segment": "MSH", "field": 9, "code": "200^Unsupported message type^HL70357", "message": f"{mtype}^{event} is not handled on this interface"}]
    if not msg.control_id:
        return "AE", [{"segment": "MSH", "field": 10, "code": "101^Required field missing^HL70357", "message": "MSH-10 message control id is empty"}]
    rule = REQUIRED[mtype]
    errors: list[dict] = []
    for need in rule["segments"]:
        if not any(msg.seg(n) for n in need.split("|")):
            errors.append({"segment": need.split("|")[0], "code": "100^Segment sequence error^HL70357", "message": f"required segment {need.replace('|', ' or ')} is missing"})
    for seg_name, n, label in rule["fields"]:
        seg = msg.seg(seg_name)
        if seg and not seg.raw(n):
            errors.append({"segment": seg_name, "field": n, "code": "101^Required field missing^HL70357", "message": f"{seg_name}-{n} {label} is empty"})
    return ("AE", errors) if errors else ("AA", [])
