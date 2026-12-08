"""The agent-facing tools. Pure functions over a Store; every result is compact,
capped, and carries `as_of` (data freshness) so an agent can reason about staleness."""

import json
import math
import statistics
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from signalmcp.corpus import AS_OF, BRANDS, PLATFORMS
from signalmcp.store import Store

MAX_LIMIT = 10
SNIPPET = 140
SPIKE_Z = 3.0
SPIKE_MIN = 15
BASELINE_MIN = 5

Brand = Annotated[str, Field(description=f"One of: {', '.join(BRANDS)}", max_length=40)]
Days = Annotated[int, Field(ge=1, le=14, description="Look-back window in days")]


class PostView(BaseModel):
    id: str
    platform: str
    date: str
    sentiment: float
    text: str


class SearchResult(BaseModel):
    as_of: str
    total_matches: int
    returned: int
    truncated: bool
    posts: list[PostView]


class DayPoint(BaseModel):
    date: str
    posts: int
    mean_sentiment: float
    spike: bool
    z: float


class TrendResult(BaseModel):
    brand: str
    as_of: str
    days: int
    total_posts: int
    net_sentiment: float
    daily: list[DayPoint]
    spike_days: list[str]
    top_tags: list[str]
    platform_split: dict[str, int]


class BrandRow(BaseModel):
    brand: str
    posts: int
    share: float
    net_sentiment: float


class CompareResult(BaseModel):
    as_of: str
    days: int
    brands: list[BrandRow]


class StatusResult(BaseModel):
    as_of: str
    posts: int
    by_platform: dict[str, int]
    accepted: int
    duplicate: int
    rejected: int
    dead_letters: int
    lag_hours: float


def _view(row) -> PostView:
    text = row["text"]
    return PostView(
        id=row["id"], platform=row["platform"], sentiment=row["sentiment"],
        date=datetime.fromtimestamp(row["ts"], UTC).strftime("%Y-%m-%d %H:%MZ"),
        text=text if len(text) <= SNIPPET else text[: SNIPPET - 1] + "…")


def _since(store: Store, days: int) -> int:
    return int((store.as_of() - timedelta(days=days)).timestamp())


def _check_brand(brand: str) -> str:
    if brand not in BRANDS:
        raise ValueError(f"unknown brand {brand!r}; valid: {list(BRANDS)}")
    return brand


def search_posts(
    store: Store, brand: Brand | None = None, query: str | None = None,
    platform: Literal["microblog", "video", "forum"] | None = None,
    days: Days = 7, limit: Annotated[int, Field(ge=1, le=MAX_LIMIT)] = 5,
    tone: Literal["negative", "positive"] | None = None,
) -> SearchResult:
    """Search recent posts by brand, keyword or platform, newest first. Max 10, text clipped."""
    where, args = ["ts >= ?"], [_since(store, days)]
    if brand:
        where.append("brand = ?")
        args.append(_check_brand(brand))
    if platform:
        where.append("platform = ?")
        args.append(platform)
    if tone:
        where.append("sentiment < 0" if tone == "negative" else "sentiment > 0")
    if query:
        where.append("(text LIKE ? ESCAPE '\\' OR tags LIKE ? ESCAPE '\\')")
        like = "%" + query.lower().replace("\\", "\\\\").replace("%", "\\%") + "%"
        args += [like, like]
    clause = " AND ".join(where)
    total = store.query(f"SELECT COUNT(*) n FROM posts WHERE {clause}", tuple(args))[0]["n"]
    rows = store.query(
        f"SELECT * FROM posts WHERE {clause} ORDER BY ts DESC, id LIMIT ?", (*args, limit))
    return SearchResult(as_of=store.as_of().isoformat(), total_matches=total,
                        returned=len(rows), truncated=total > len(rows),
                        posts=[_view(r) for r in rows])


def _daily(store: Store, brand: str, days: int) -> list[tuple[str, int, float]]:
    rows = store.query(
        "SELECT date(ts,'unixepoch') d, COUNT(*) n, AVG(sentiment) s FROM posts "
        "WHERE brand=? AND ts>=? GROUP BY d ORDER BY d", (brand, _since(store, days)))
    return [(r["d"], r["n"], r["s"]) for r in rows]


def spike_flags(counts: list[int]) -> list[tuple[bool, float]]:
    """z-score of each day against all earlier days; needs a baseline and a minimum volume."""
    out: list[tuple[bool, float]] = []
    for i, c in enumerate(counts):
        base = counts[:i]
        if len(base) < BASELINE_MIN:
            out.append((False, 0.0))
            continue
        sd = max(statistics.pstdev(base), 1.0)
        z = (c - statistics.fmean(base)) / sd
        out.append((z >= SPIKE_Z and c >= SPIKE_MIN, round(z, 1)))
    return out


def topic_trend(store: Store, brand: Brand, days: Days = 7) -> TrendResult:
    """Daily volume and sentiment for one brand, spike days (z-score), top hashtags, platforms."""
    _check_brand(brand)
    window = max(days, BASELINE_MIN + 1)
    series = _daily(store, brand, 14 if window > days else days)
    flags = spike_flags([n for _, n, _ in series])
    cutoff = (store.as_of() - timedelta(days=days)).strftime("%Y-%m-%d")
    daily = [DayPoint(date=d, posts=n, mean_sentiment=round(s, 2), spike=f, z=z)
             for (d, n, s), (f, z) in zip(series, flags, strict=True) if d >= cutoff]
    since = _since(store, days)
    rows = store.query("SELECT tags, platform, sentiment FROM posts WHERE brand=? AND ts>=?",
                       (brand, since))
    tags: dict[str, int] = {}
    split: dict[str, int] = {}
    for r in rows:
        for t in filter(None, r["tags"].split(",")):
            tags[t] = tags.get(t, 0) + 1
        split[r["platform"]] = split.get(r["platform"], 0) + 1
    net = math.fsum(r["sentiment"] for r in rows) / len(rows) if rows else 0.0
    return TrendResult(
        brand=brand, as_of=store.as_of().isoformat(), days=days, total_posts=len(rows),
        net_sentiment=round(net, 2), daily=daily,
        spike_days=[p.date for p in daily if p.spike],
        top_tags=[t for t, _ in sorted(tags.items(), key=lambda kv: (-kv[1], kv[0]))[:3]],
        platform_split=dict(sorted(split.items())))


def compare_brands(store: Store, days: Days = 7) -> CompareResult:
    """Post volume, share of voice and net sentiment for every tracked brand."""
    since = _since(store, days)
    rows = {b: store.query("SELECT sentiment FROM posts WHERE brand=? AND ts>=?", (b, since))
            for b in BRANDS}
    total = sum(len(v) for v in rows.values()) or 1
    return CompareResult(as_of=store.as_of().isoformat(), days=days, brands=[
        BrandRow(brand=b, posts=len(v), share=round(len(v) / total, 2),
                 net_sentiment=round(math.fsum(r["sentiment"] for r in v) / len(v), 2)
                 if v else 0.0) for b, v in rows.items()])


def get_post(store: Store, post_id: Annotated[str, Field(max_length=64)]) -> PostView:
    """Fetch one post by id, for example 'microblog:mb12'."""
    rows = store.query("SELECT * FROM posts WHERE id=?", (post_id,))
    if not rows:
        raise ValueError(f"no post with id {post_id!r}")
    return _view(rows[0])


def ingest_status(store: Store) -> StatusResult:
    """Pipeline health: post counts, accepted/duplicate/rejected, dead letters, freshness."""
    s = store.stats()
    t = s["totals"]
    lag = (AS_OF - store.as_of()).total_seconds() / 3600
    return StatusResult(as_of=s["as_of"], posts=s["posts"], by_platform=s["by_platform"],
                        accepted=t["accepted"], duplicate=t["duplicate"],
                        rejected=t["rejected"], dead_letters=s["dead_letters"],
                        lag_hours=round(max(lag, 0.0), 1))


def approx_tokens(result: BaseModel) -> int:
    return max(1, len(json.dumps(result.model_dump())) // 4)


__all__ = ["BRANDS", "PLATFORMS", "approx_tokens", "compare_brands", "get_post",
           "ingest_status", "search_posts", "spike_flags", "topic_trend"]
