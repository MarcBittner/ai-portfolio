"""Reads one brand folder. Every fault names the file and the field."""
import csv
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path


class InputFault(ValueError):
    pass


@dataclass
class Ad:
    uses: str  # "post": ran on the post itself; "copy": ran on a second upload
    start: float
    views: int | None


@dataclass
class Reading:
    shown: int | None  # the total the network shows, with whatever it includes
    organic: int | None  # only where the network states it apart
    engaged: int


@dataclass
class Post:
    id: str
    set: str
    network: str
    format: str
    title: str
    created: float
    deleted: bool = False
    shown: int | None = None
    organic: int | None = None
    ads: list = field(default_factory=list)
    readings: dict = field(default_factory=dict)


def _get(obj, path, file, where):
    for key in path.split("."):
        if not isinstance(obj, dict) or key not in obj:
            raise InputFault(f"{file}: {where} has no field '{path}'")
        obj = obj[key]
    return obj


def _number(value, file, name):
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise InputFault(f"{file}: field '{name}' is not a whole number: {value!r}") from None
    if number < 0:
        raise InputFault(f"{file}: field '{name}' is below zero")
    return number


def _time(text, file, name):
    for form in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S"):
        try:
            moment = datetime.strptime(text, form)
        except (TypeError, ValueError):
            continue
        return (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).timestamp()
    raise InputFault(f"{file}: field '{name}' is not a time: {text!r}")


def _json(folder, name):
    try:
        return json.loads((folder / name).read_text())
    except FileNotFoundError:
        raise InputFault(f"{name}: the file is missing") from None
    except json.JSONDecodeError as e:
        raise InputFault(f"{name}: not JSON at line {e.lineno}") from None


def _metrics(item, file, where):
    out = {}
    for entry in _get(item, "insights.data", file, where):
        values = _get(entry, "values", file, where)
        out[_get(entry, "name", file, where)] = values
    return out


def _tiktok(folder, which):
    file = "tiktok_videos.json"
    for item in _get(_json(folder, file), "data.videos", file, "the file"):
        where = f"video {item.get('id')}"
        post = Post(_get(item, "id", file, where), which, "tiktok", "video",
                    item.get("video_description", ""), _number(_get(item, "create_time", file, where), file,
                                                               "create_time"), "error" in item)
        if not post.deleted:
            post.shown = _number(_get(item, "view_count", file, where), file, "view_count")
        yield post


def _instagram(folder, which):
    file = "instagram_media.json"
    for item in _get(_json(folder, file), "data", file, "the file"):
        where = f"media {item.get('id')}"
        post = Post(_get(item, "id", file, where), which, "instagram",
                    _get(item, "media_product_type", file, where).lower(), item.get("caption", ""),
                    _time(_get(item, "timestamp", file, where), file, "timestamp"), "error" in item)
        if not post.deleted:
            m = _metrics(item, file, where)
            if "views" not in m:
                raise InputFault(f"{file}: {where} has no field 'views'")
            post.organic = _number(m["views"][0].get("value"), file, "views")
            if "total_views" in m:
                post.shown = _number(m["total_views"][0].get("value"), file, "total_views")
        yield post


def _facebook(folder, which):
    file = "facebook_posts.json"
    for item in _get(_json(folder, file), "data", file, "the file"):
        where = f"post {item.get('id')}"
        post = Post(_get(item, "id", file, where), which, "facebook", _get(item, "type", file, where),
                    item.get("message", ""),
                    _time(_get(item, "created_time", file, where), file, "created_time"), "error" in item)
        if not post.deleted:
            m = _metrics(item, file, where)
            if "post_media_view" not in m:
                raise InputFault(f"{file}: {where} has no field 'post_media_view'")
            split = {v.get("is_from_ads"): _number(v.get("value"), file, "post_media_view")
                     for v in m["post_media_view"]}
            if set(split) != {"0", "1"}:
                raise InputFault(f"{file}: {where} needs post_media_view split by 'is_from_ads'")
            post.organic, post.shown = split["0"], split["0"] + split["1"]
        yield post


def _linkedin(folder, which):
    stats_file, file = "linkedin_statistics.json", "linkedin_posts.json"
    stats = {_get(e, "share", stats_file, "an element"): e
             for e in _get(_json(folder, stats_file), "elements", stats_file, "the file")}
    for item in _get(_json(folder, file), "elements", file, "the file"):
        urn = _get(item, "id", file, "an element")
        post = Post(urn.rsplit(":", 1)[-1], which, "linkedin", _get(item, "mediaType", file, urn),
                    item.get("commentary", ""), _number(_get(item, "createdAt", file, urn), file, "createdAt") / 1000,
                    urn not in stats)
        if urn in stats:
            value = _get(stats[urn], "totalShareStatistics.impressionCount", stats_file, urn)
            post.organic = post.shown = _number(value, stats_file, "impressionCount")
        yield post


def _ads(folder):
    """Yields (post id, Ad) from the four ad account files."""
    file = "tiktok_ads.json"
    for row in _get(_json(folder, file), "data.list", file, "the file"):
        ad = _get(row, "ad", file, "a row")
        views = row.get("metrics", {}).get("video_play_actions")
        yield _get(ad, "tiktok_item_id", file, "a row"), Ad(
            _get(ad, "creative_uses", file, "a row"),
            _time(_get(ad, "schedule_start_time", file, "a row"), file, "schedule_start_time"),
            None if views is None else _number(views, file, "video_play_actions"))
    for file in ("instagram_ads.json", "facebook_ads.json"):
        for row in _get(_json(folder, file), "data", file, "the file"):
            views = row.get("impressions")
            yield _get(row, "post_id", file, "a row"), Ad(
                _get(row, "creative_uses", file, "a row"),
                _time(_get(row, "start_time", file, "a row"), file, "start_time"),
                None if views is None else _number(views, file, "impressions"))
    file = "linkedin_ads.json"
    for row in _get(_json(folder, file), "elements", file, "the file"):
        views = row.get("impressions")
        yield _get(row, "share", file, "an element").rsplit(":", 1)[-1], Ad(
            _get(row, "creativeUses", file, "an element"),
            _number(_get(row, "startAt", file, "an element"), file, "startAt") / 1000,
            None if views is None else _number(views, file, "impressions"))


def _readings(folder, posts):
    file = "readings.csv"
    try:
        rows = list(csv.DictReader((folder / file).open()))
    except FileNotFoundError:
        raise InputFault(f"{file}: the file is missing") from None
    for row in rows:
        post = posts.get(row.get("post_id"))
        if post is None:
            raise InputFault(f"{file}: 'post_id' {row.get('post_id')!r} is in no post file")
        age = _number(row.get("age_h"), file, "age_h")
        organic = None if row.get("views") in (None, "") else _number(row["views"], file, "views")
        total = None if row.get("total_views") in (None, "") else _number(row["total_views"], file, "total_views")
        engaged = _number(row.get("shares"), file, "shares") + _number(row.get("saves") or 0, file, "saves")
        if post.network == "linkedin":
            total = organic
        elif post.network == "instagram" and total is None and not any(
                a.uses == "post" and (a.start - post.created) / 3600 < age for a in post.ads):
            total = organic  # no ad had run yet, so the organic count is the whole count
        post.readings[age] = Reading(total, organic, engaged)


def load_brand(folder):
    folder = Path(folder)
    meta = _json(folder, "brand.json")
    for key in ("brand", "as_of", "utc_offset_hours", "week_start", "week_end"):
        _get(meta, key, "brand.json", "the file")
    posts = {}
    for which in ("older", "week"):
        sub = folder / which
        for parse in (_tiktok, _instagram, _facebook, _linkedin):
            for post in parse(sub, which):
                posts[post.id] = post
        for post_id, ad in _ads(sub):
            if post_id in posts:
                posts[post_id].ads.append(ad)
        _readings(sub, {k: p for k, p in posts.items() if p.set == which})
    meta["as_of_ts"] = datetime.fromisoformat(meta["as_of"]).timestamp()
    return {"meta": meta, "posts": posts}
