"""The alarm trade's internet message (SIA DC-09) with Contact ID event codes.

Frame: LF, CRC (4 hex digits), length (0 and 3 hex digits), body, CR. Length and CRC cover the
body, from its first quote mark to the character before the CR.
"""
import re
from datetime import UTC, datetime

BODY = re.compile(r'"ADM-CID"(\d{4})R0L0#(\w{3,16})\[#\2\|1(\d{3}) \d\d (\d{3})\]_(\d\d:\d\d:\d\d,\d\d-\d\d-\d{4})')


class Refused(ValueError):
    pass


def crc(data: bytes) -> int:
    value = 0
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = (value >> 1) ^ 0xA001 if value & 1 else value >> 1
    return value


def _wrap(body: str) -> bytes:
    data = body.encode("ascii")
    return b"\n%04X0%03X%s\r" % (crc(data), len(data), data)


def frame(e: dict) -> bytes:
    stamp = datetime.fromtimestamp(e["t"], UTC).strftime("%H:%M:%S,%m-%d-%Y")
    return _wrap(f'"ADM-CID"{e["seq"]:04d}R0L0#{e["acct"]}[#{e["acct"]}|1{e["code"]} 01 {e["zone"]}]_{stamp}')


def parse(raw: bytes) -> dict:
    if len(raw) < 11 or raw[:1] != b"\n" or raw[-1:] != b"\r":
        raise Refused("cut short or no frame")
    body = raw[9:-1]
    try:
        check, length = int(raw[1:5], 16), int(raw[5:9], 16)
    except ValueError:
        raise Refused("header cannot be read") from None
    if length != len(body):
        raise Refused("wrong length")
    if check != crc(body):
        raise Refused("wrong check sum")
    m = BODY.fullmatch(body.decode("ascii", "replace"))
    if not m:
        raise Refused("message cannot be read")
    seq, acct, code, zone, stamp = m.groups()
    t = int(datetime.strptime(stamp, "%H:%M:%S,%m-%d-%Y").replace(tzinfo=UTC).timestamp())
    return {"seq": int(seq), "acct": acct, "code": code, "zone": zone, "t": t}


def ack(m: dict) -> bytes:
    return _wrap(f'"ACK"{m["seq"]:04d}R0L0#{m["acct"]}[]')


def nak() -> bytes:
    """Asks the device to send again."""
    return _wrap('"NAK"0000R0L0A0[]')
