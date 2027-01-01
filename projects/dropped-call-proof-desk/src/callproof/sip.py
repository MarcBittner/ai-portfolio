"""SIP messages as they stand in a capture, with the few fields a dropped call turns on."""

import re
from dataclasses import dataclass, field

METHODS = ("INVITE", "ACK", "BYE", "CANCEL", "OPTIONS", "REGISTER", "UPDATE", "PRACK", "INFO", "REFER", "NOTIFY",
           "SUBSCRIBE", "MESSAGE", "PUBLISH")
SHORT = {"i": "call-id", "f": "from", "t": "to", "m": "contact", "v": "via", "l": "content-length", "x": "session-expires",
         "c": "content-type", "k": "supported"}
STARTS = tuple(f"{m} ".encode() for m in METHODS) + (b"SIP/2.0 ",)


@dataclass
class Message:
    t: float
    src: str
    sport: int
    dst: str
    dport: int
    raw: str
    method: str  # of the request, or of the request that is being answered
    status: int  # 0 for a request
    phrase: str
    cseq: int
    headers: dict[str, list[str]] = field(repr=False)
    body: str = field(repr=False)

    @property
    def call_id(self) -> str:
        return self.get("call-id")

    def get(self, name: str) -> str:
        values = self.headers.get(name)
        return values[0] if values else ""

    @property
    def label(self) -> str:
        return f"{self.status} {self.phrase}".strip() if self.status else self.method

    @property
    def key(self) -> tuple:
        """Equal for the same message at two capture points, and for its resends."""
        branch = re.search(r"branch=([^;,\s]+)", self.get("via"))
        return self.method, self.status, self.cseq, branch[1] if branch else ""

    @property
    def contact_host(self) -> str:
        return uri_host(self.get("contact"))

    @property
    def media(self) -> tuple[str, int] | None:
        """Where the sender of this message wants to receive audio."""
        port = re.search(r"^m=audio (\d+)", self.body, re.MULTILINE)
        if not port or not int(port[1]):
            return None
        section = self.body[port.start():]
        address = re.search(r"^c=IN IP4 ([\d.]+)", section, re.MULTILINE) or re.search(r"^c=IN IP4 ([\d.]+)", self.body, re.MULTILINE)
        return (address[1], int(port[1])) if address else None

    @property
    def reason(self) -> tuple[str, int, str] | None:
        found = re.search(r"(Q\.850|SIP)\s*;.*?cause\s*=\s*(\d+)", self.get("reason"), re.IGNORECASE)
        if not found:
            return None
        text = re.search(r'text\s*=\s*"([^"]*)"', self.get("reason"), re.IGNORECASE)
        return found[1].upper(), int(found[2]), text[1] if text else ""

    @property
    def session_timer(self) -> tuple[int, str] | None:
        found = re.match(r"\s*(\d+)", self.get("session-expires"))
        if not found:
            return None
        refresher = re.search(r"refresher\s*=\s*(uac|uas)", self.get("session-expires"), re.IGNORECASE)
        return int(found[1]), refresher[1].lower() if refresher else ""

    def number(self, header: str) -> str:
        found = re.search(r"(?:sip|sips|tel):([^@;>]+)", self.get(header), re.IGNORECASE)
        return found[1] if found else ""


def uri_host(value: str) -> str:
    found = re.search(r"sips?:(?:[^@>]*@)?([^:;>\s]+)", value, re.IGNORECASE)
    return found[1] if found else ""


def is_private(address: str) -> bool:
    """Addresses that the internet does not route: RFC 1918 and carrier-grade NAT."""
    parts = address.split(".")
    if len(parts) != 4 or not all(p.isdigit() for p in parts):
        return False
    a, b = int(parts[0]), int(parts[1])
    return a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168) or (a == 100 and 64 <= b <= 127)


def parse(t: float, src: str, sport: int, dst: str, dport: int, data: bytes) -> Message | None:
    if not data.startswith(STARTS):
        return None
    raw = data.decode("utf-8", "replace")
    head, _, body = raw.partition("\r\n\r\n")
    lines = re.sub(r"\r?\n[ \t]+", " ", head).splitlines()
    headers: dict[str, list[str]] = {}
    for line in lines[1:]:
        name, colon, value = line.partition(":")
        if colon:
            name = name.strip().lower()
            headers.setdefault(SHORT.get(name, name), []).append(value.strip())
    cseq = re.match(r"(\d{1,10})\s+(\w+)", (headers.get("cseq") or [""])[0])
    if not cseq or not headers.get("call-id"):
        return None
    first = lines[0].split(" ", 2)
    status, phrase = 0, ""
    if first[0] == "SIP/2.0":
        if len(first) < 2 or not first[1].isdigit():
            return None
        status, phrase = int(first[1]), first[2] if len(first) > 2 else ""
    method = cseq[2].upper() if status else first[0]
    return Message(t, src, sport, dst, dport, raw, method, status, phrase, int(cseq[1]), headers, body)
