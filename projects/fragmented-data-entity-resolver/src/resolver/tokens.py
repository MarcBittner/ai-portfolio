"""Source-side tokenisation. The linker only ever receives `Tokens`, never raw fields.

Exact fields (email, phone, date of birth) become keyed HMAC tokens; names and
addresses become Bloom-filter encodings of character bigrams (the standard
privacy-preserving record-linkage construction), compared with the Dice coefficient.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
from dataclasses import dataclass

from resolver.data import FIRST, Record

SALT = os.environ.get("LINK_SALT", "demo-shared-secret").encode()
BITS = 512
HASHES = 4
NICK = {n: f[0].lower() for f in FIRST for n in [f[1]] if n}
ABBR = {"street": "st", "avenue": "ave", "road": "rd", "drive": "dr"}


@dataclass(frozen=True)
class Tokens:
    id: str
    source: str
    email: str | None
    phone: str | None
    dob: frozenset[str]
    first: int
    last: int
    addr: int
    last_blocks: frozenset[str]
    mask: dict[str, str]


def _h(label: str, value: str) -> str:
    return hmac.new(SALT, f"{label}|{value}".encode(), hashlib.sha256).hexdigest()[:24]


def _bloom(label: str, text: str) -> int:
    text = f"_{text}_"
    out = 0
    for i in range(len(text) - 1):
        d = hmac.new(SALT, f"{label}|{text[i:i + 2]}".encode(), hashlib.sha256).digest()
        for k in range(HASHES):
            out |= 1 << (int.from_bytes(d[2 * k:2 * k + 2], "big") % BITS)
    return out


def dice(a: int, b: int) -> float:
    pa, pb = a.bit_count(), b.bit_count()
    return 2 * (a & b).bit_count() / (pa + pb) if pa + pb else 0.0


def norm_email(e: str) -> str:
    e = e.strip().lower()
    if "@" not in e:
        return ""
    user, dom = e.split("@", 1)
    user = user.split("+", 1)[0]
    if dom in ("gmail.com", "googlemail.com"):
        user = user.replace(".", "")
    return f"{user}@{dom}"


def norm_phone(p: str) -> str:
    d = re.sub(r"\D", "", p)
    return d[-10:] if len(d) >= 10 else ""


def norm_first(f: str) -> str:
    f = re.sub(r"[^a-z]", "", f.lower())
    return NICK.get(f, f)


def norm_addr(a: str) -> str:
    words = re.sub(r"[^a-z0-9 ]", " ", a.lower()).split()
    return " ".join(ABBR.get(w, w) for w in words)


def dob_variants(d: str) -> frozenset[str]:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or ""):
        return frozenset()
    y, m, dd = d.split("-")
    out = {d}
    if int(dd) <= 12:
        out.add(f"{y}-{dd}-{m}")
    return frozenset(_h("dob", v) for v in out)


def _mask_name(s: str) -> str:
    return s[:1] + "*" * max(len(s) - 1, 1) if s else "-"


def _mask_email(e: str) -> str:
    return f"{e[:1]}***@{e.split('@')[1]}" if "@" in e else "-"


def _mask_phone(p: str) -> str:
    d = norm_phone(p)
    return f"***-***-{d[-2:]}" if d else "-"


def tokenize(r: Record) -> Tokens:
    email, phone = norm_email(r.email), norm_phone(r.phone)
    last = re.sub(r"[^a-z]", "", r.last.lower())
    first = norm_first(r.first)
    blocks = {_h("lb", last[:3]), _h("lb", last[-3:])} if len(last) >= 3 else set()
    return Tokens(
        id=r.id, source=r.source,
        email=_h("email", email) if email else None,
        phone=_h("phone", phone) if phone else None,
        dob=dob_variants(r.dob),
        first=_bloom("first", first), last=_bloom("last", last),
        addr=_bloom("addr", norm_addr(r.address)) if r.address else 0,
        last_blocks=frozenset(blocks),
        mask={"name": f"{_mask_name(r.first)} {_mask_name(r.last)}", "email": _mask_email(r.email),
              "phone": _mask_phone(r.phone), "dob": (r.dob[:4] + "-**-**") if r.dob else "-",
              "address": (r.address.split(",")[-1].strip() if r.address else "-")},
    )
