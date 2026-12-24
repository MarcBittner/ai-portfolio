"""Dates and amounts as people type them. The same text can mean two things, so the style is always given."""
import re
from datetime import date
from functools import lru_cache

_ISO = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:[T ].*)?")
_PARTS = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})")
_US = re.compile(r"-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
_EU = re.compile(r"-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?")


@lru_cache(20_000)
def read_date(text: str | None, style: str) -> str | None:
    """style is 'mdy' or 'dmy'. Year first needs no style."""
    if not text:
        return None
    if m := _ISO.fullmatch(text):
        y, mo, d = map(int, m.groups())
    elif m := _PARTS.fullmatch(text):
        a, b, y = map(int, m.groups())
        mo, d = (a, b) if style == "mdy" else (b, a)
    else:
        return None
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return None


@lru_cache(20_000)
def read_amount(text: str | None, style: str) -> float | None:
    """style 'point' reads 1,234.56 and style 'comma' reads 1.234,56. Other currencies than dollars are not read."""
    if not text or len(text) > 30:
        return None
    bare = re.sub(r"[\s$]|USD", "", text)
    if style == "point":
        return float(bare.replace(",", "")) if _US.fullmatch(bare) else None
    return float(bare.replace(".", "").replace(",", ".")) if _EU.fullmatch(bare) else None


def site(text: str | None) -> str | None:
    """The part of a web address that names the firm. A page on a social network is named by its path."""
    bare = re.sub(r"^https?://|^www\.", "", (text or "").strip().lower())
    bare = re.sub(r"^www\.", "", bare).rstrip("/")
    host, _, path = bare.partition("/")
    if host in ("facebook.com", "instagram.com", "linkedin.com"):
        return f"{host}/{path}" if path else None
    return host or None
