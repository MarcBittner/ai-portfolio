"""Normalise platform-native payloads into one post schema, and enrich them."""

import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from signalmcp.corpus import AS_OF, BRANDS

MAX_TEXT = 1000
FUTURE_SLACK = timedelta(hours=1)

_POSITIVE = {"great", "excellent", "love", "fast", "smooth", "early", "impressed",
             "good", "quickly", "deal"}
_NEGATIVE = {"poor", "broke", "terrible", "delay", "awful", "frustrating", "disappointed",
             "expensive", "unsafe", "never", "dies", "waiting", "again"}
_TAG = re.compile(r"#([a-z][a-z0-9_]{1,30})", re.IGNORECASE)
_WORD = re.compile(r"[a-z']+")


class Reject(Exception):
    pass


@dataclass(frozen=True)
class Post:
    id: str
    platform: str
    author: str
    ts: int
    text: str
    brand: str | None
    sentiment: float
    tags: tuple[str, ...]
    content_hash: str


_FIELDS = {
    "microblog": ("id", "text", "user", "created_at"),
    "video": ("video_id", "caption", "channel", "ts"),
    "forum": ("post_id", "body", "author", "posted"),
}


def _parse_time(platform: str, value) -> datetime:
    try:
        if platform == "video":
            return datetime.fromtimestamp(int(value), UTC)
        if platform == "forum":
            return datetime.strptime(str(value), "%m/%d/%Y %H:%M").replace(tzinfo=UTC)
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(UTC)
    except (ValueError, TypeError, OverflowError, OSError) as exc:
        raise Reject("unparseable timestamp") from exc


def detect_brand(text: str) -> str | None:
    low = text.lower()
    hits = [b for b in BRANDS if b.lower() in low]
    return hits[0] if len(hits) == 1 else None


def sentiment(text: str) -> float:
    words = _WORD.findall(text.lower())
    if not words:
        return 0.0
    score = sum(w in _POSITIVE for w in words) - sum(w in _NEGATIVE for w in words)
    return max(-1.0, min(1.0, score / 3))


def normalise(platform: str, raw: dict, now: datetime = AS_OF) -> Post:
    if platform not in _FIELDS:
        raise Reject(f"unknown platform {platform!r}")
    if not isinstance(raw, dict):
        raise Reject("record is not an object")
    id_f, text_f, author_f, time_f = _FIELDS[platform]
    missing = [f for f in (id_f, text_f, author_f, time_f) if raw.get(f) in (None, "")]
    if missing:
        raise Reject(f"missing field {missing[0]}")
    text = " ".join(str(raw[text_f]).split())
    if len(text) > MAX_TEXT:
        raise Reject("text too long")
    when = _parse_time(platform, raw[time_f])
    if when > now + FUTURE_SLACK:
        raise Reject("timestamp in the future")
    author = hashlib.sha1(f"{platform}:{raw[author_f]}".encode()).hexdigest()[:10]
    return Post(
        id=f"{platform}:{raw[id_f]}", platform=platform, author=author,
        ts=int(when.timestamp()), text=text, brand=detect_brand(text),
        sentiment=round(sentiment(text), 2),
        tags=tuple(sorted({t.lower() for t in _TAG.findall(text)})),
        content_hash=hashlib.sha1(f"{platform}:{author}:{text.lower()}".encode()).hexdigest(),
    )
