"""Synthetic, fictional social posts in three platform-native payload shapes."""

import random
from datetime import UTC, datetime, timedelta

BRANDS = ("Lumen Bikes", "Fernhill Tea", "Quark Sneakers")
PLATFORMS = ("microblog", "video", "forum")
AS_OF = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
DAYS = 14

_POS = {
    "price": "{b} dropped the price and it is a great deal",
    "quality": "{b} quality is excellent, love it",
    "delivery": "{b} arrived early, delivery was fast and smooth",
    "support": "{b} support fixed my issue quickly, impressed",
    "battery": "{b} battery lasts all week, really good",
}
_NEG = {
    "price": "{b} price went up again, too expensive",
    "quality": "{b} quality is poor, it broke in a week, terrible",
    "delivery": "{b} delivery delay again, still waiting, awful",
    "support": "{b} support never replied, frustrating",
    "battery": "{b} battery dies fast, disappointed",
}
_NEUTRAL = "Anyone tried {b}? Thinking about it"
_SPIKE_DAY = (AS_OF - timedelta(days=1)).date()


def _text(rng: random.Random, brand: str, spike: bool) -> str:
    if spike:
        return _NEG["delivery"].format(b=brand) + " #delivery"
    topic = rng.choice(list(_POS))
    roll = rng.random()
    if roll < 0.5:
        return _POS[topic].format(b=brand) + f" #{topic}"
    if roll < 0.8:
        return _NEG[topic].format(b=brand) + f" #{topic}"
    return _NEUTRAL.format(b=brand)


def _raw(platform: str, n: int, when: datetime, text: str, author: str) -> dict:
    if platform == "microblog":
        return {"id": f"mb{n}", "text": text, "user": author,
                "created_at": when.isoformat().replace("+00:00", "Z")}
    if platform == "video":
        return {"video_id": f"vd{n}", "caption": text, "channel": author,
                "ts": int(when.timestamp())}
    return {"post_id": f"fr{n}", "body": text, "author": author,
            "posted": when.strftime("%m/%d/%Y %H:%M")}


def history(seed: int = 7) -> list[tuple[str, dict]]:
    """Fourteen days of posts; Quark Sneakers yesterday is a delivery-complaint spike."""
    rng = random.Random(seed)
    out: list[tuple[str, dict]] = []
    n = 0
    for d in range(DAYS):
        day = (AS_OF - timedelta(days=DAYS - 1 - d)).date()
        for brand in BRANDS:
            spike = brand == "Quark Sneakers" and day == _SPIKE_DAY
            count = 40 if spike else rng.randint(6, 10)
            for _ in range(count):
                n += 1
                when = datetime(day.year, day.month, day.day, rng.randint(0, 11),
                                rng.randint(0, 59), tzinfo=UTC)
                platform = rng.choice(PLATFORMS)
                author = f"user_{rng.randint(1, 120)}"
                out.append((platform, _raw(platform, n, when, _text(rng, brand, spike),
                                           author)))
    return out


def burst() -> list[tuple[str, dict]]:
    """A live feed burst: a recall rumour about Lumen Bikes, replays, and bad records."""
    when = AS_OF - timedelta(minutes=20)
    rows: list[tuple[str, dict]] = []
    for i in range(24):
        text = (f"Lumen Bikes recall rumour: brake issue reported, unsafe, "
                f"terrible if true #recall #safety {i}")
        platform = PLATFORMS[i % 3]
        rows.append((platform, _raw(platform, 9000 + i, when + timedelta(seconds=i * 30),
                                    text, f"user_{200 + i}")))
    first = history()[0]
    rows += [first, first]
    rows.append(("microblog", {"id": "mb9100", "user": "user_1",
                               "created_at": "2026-12-07T11:00:00Z"}))
    rows.append(("video", {"video_id": "vd9101", "caption": "Lumen Bikes",
                           "channel": "x", "ts": "not-a-time"}))
    rows.append(("forum", {"post_id": "fr9102", "body": "Lumen Bikes from the future",
                           "author": "u", "posted": "01/01/2030 00:00"}))
    rows.append(("pigeon", {"id": "p1", "text": "Lumen Bikes"}))
    return rows
