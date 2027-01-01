"""The sorting. Daily readings sit in SQLite; each rule is one small function a second analyst can read."""
import sqlite3
import statistics
from datetime import UTC, datetime

AGES = (6, 12, 24, 48, 72, 96, 120, 144, 168)
CHOICES = {
    "total": "Most views, as the network shows them",
    "earned": "Views without an ad, against your normal",
    "shares": "Shares and saves for each 1,000 views",
}
HIT_TIMES = 2.0
MIN_EARLIER = 10
LAST = 30
REPLAY_ALLOWANCE = 0.15  # our own assumption: how much replays may add to ad views in TikTok's one number

# The last 30 earlier posts of the same network and format, read at the same age. For the earned
# measure a post that already had an ad by that age is left out.
NORMAL_SQL = {
    metric: f"""
    SELECT r.{metric} FROM posts p JOIN readings r ON r.post_id = p.id AND r.age_h = :age
    WHERE p.network = :network AND p.format = :format AND p.created < :created AND r.{metric} IS NOT NULL
    {'''AND NOT EXISTS (SELECT 1 FROM ads a WHERE a.post_id = p.id AND a.uses = 'post'
                        AND (a.start - p.created) / 3600.0 < :age)''' if metric == 'earned' else ''}
    ORDER BY p.created DESC LIMIT {LAST}"""
    for metric in ("earned", "shown", "rate")
}


def rate(network, reading):
    """Shares and saves per 1,000 views. Instagram's are organic, so they stand beside organic views."""
    views = reading.organic if network == "instagram" else reading.shown
    return None if not views else reading.engaged * 1000 / views


def database(brand):
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript("""
        CREATE TABLE posts (id TEXT PRIMARY KEY, network TEXT, format TEXT, created REAL);
        CREATE TABLE ads (post_id TEXT, uses TEXT, start REAL);
        CREATE TABLE readings (post_id TEXT, age_h INT, shown INT, organic INT, earned INT, rate REAL,
                               PRIMARY KEY (post_id, age_h));
        CREATE INDEX by_kind ON posts (network, format, created);
    """)
    for p in brand["posts"].values():
        db.execute("INSERT INTO posts VALUES (?,?,?,?)", (p.id, p.network, p.format, p.created))
        db.executemany("INSERT INTO ads VALUES (?,?,?)", [(p.id, a.uses, a.start) for a in p.ads])
        db.executemany("INSERT INTO readings VALUES (?,?,?,?,?,?)", [
            (p.id, age, r.shown, r.organic, r.organic if r.organic is not None else r.shown, rate(p.network, r))
            for age, r in p.readings.items()])
    return db


def normal(db, post, age, metric):
    """Median and middle half of the earlier posts, or None where there are too few."""
    values = [row[0] for row in db.execute(NORMAL_SQL[metric], {
        "age": age, "network": post.network, "format": post.format, "created": post.created})]
    if len(values) < MIN_EARLIER:
        return None
    low, mid, high = statistics.quantiles(values, n=4)
    return {"median": mid, "low": low, "high": high, "count": len(values)}


def post_ads(post):
    return [a for a in post.ads if a.uses == "post"]


def bought_views(post):
    """Views of the post that came from an ad: 0 without one, None where nothing says."""
    ads = post_ads(post)
    if not ads:
        return 0
    if post.network in ("facebook", "instagram") and post.shown is not None and post.organic is not None:
        return post.shown - post.organic  # the network itself splits them
    if any(a.views is None for a in ads):
        return None
    return sum(a.views for a in ads)


def earned_views(post):
    """(low, high) of the views people got without an ad; a range only for TikTok."""
    if post.organic is not None:
        return post.organic, post.organic
    if post.shown is None:
        return None
    ad = bought_views(post)
    if ad is None:
        return None
    if ad == 0:
        return post.shown, post.shown
    return max(0, round(post.shown - ad * (1 + REPLAY_ALLOWANCE))), max(0, post.shown - ad)


def bought_share(post):
    ad = bought_views(post)
    if ad is None:
        return None
    # TikTok's one number, and a total that the network states, already hold the ad views.
    inside = post.network == "tiktok" or (post.network in ("facebook", "instagram") and post.shown is not None)
    whole = post.shown if inside else (post.organic or 0) + ad
    return min(1.0, ad / whole) if whole else 0.0


def age_hours(brand, post):
    return (brand["meta"]["as_of_ts"] - post.created) / 3600


def files_fault(post):
    ad = bought_views(post)
    if post.shown is None or ad is None:
        return None
    if post.network == "tiktok" and ad > post.shown:
        return (f"The files disagree: the ad account counts {ad:,} ad views, the post's own number is only "
                f"{post.shown:,}. They were read at different times.")
    if post.organic is not None and post.organic > post.shown:
        return "The files disagree: views without ads are larger than the total. They were read at different times."
    return None


def verdict(db, brand, post, choice):
    """What the chosen rule says about one post, and the figures it used."""
    out = {"group": "cannot", "reason": None, "times": None, "value": None, "normal": None, "age_used": None,
           "range": None}

    def cannot(reason):
        out["reason"] = reason
        return out

    if post.deleted:
        return cannot("The post was deleted, so the network no longer answers for it.")
    age = age_hours(brand, post)
    reached = [a for a in AGES if a <= age and a in post.readings]
    if not reached:
        return cannot("It is too new: no reading yet.")
    now = reached[-1]
    if fault := files_fault(post):
        return cannot(fault)

    def judge(low, high, at, metric):
        base = normal(db, post, at, metric)
        out["age_used"] = at
        if base is None:
            return cannot(f"No normal yet: fewer than {MIN_EARLIER} earlier {post.network} posts of this kind.")
        out.update(normal=base, value=low, times=low / base["median"])
        if low / base["median"] >= HIT_TIMES:
            out["group"] = "hit"
        elif high / base["median"] < HIT_TIMES:
            share = bought_share(post)
            out["group"] = "bought" if share is not None and share >= 0.5 else "normal"
        else:
            out["range"] = (low, high)
            return cannot(f"The range for views without ads, {low:,} to {high:,}, crosses the line for a hit "
                          f"({round(HIT_TIMES * base['median']):,}).")
        return out

    if choice == "total":
        shown = post.readings[now].shown
        if shown is None:
            return cannot("The network shows this account no total that holds the ad views. "
                          "That part is missing, not zero.")
        return judge(shown, shown, now, "shown")
    if choice == "shares":
        value = rate(post.network, post.readings[now])
        if value is None:
            return cannot("There are no views to divide the shares by.")
        return judge(value, value, now, "rate")

    starts = [(a.start - post.created) / 3600 for a in post_ads(post)]
    ad_start = min(starts) if starts else None
    if ad_start is None or ad_start >= now:
        r = post.readings[now]
        value = r.organic if r.organic is not None else r.shown
        return judge(value, value, now, "earned")
    if ad_start < 1:
        return cannot("The ad ran from the first hour, so there is no time without it to judge.")
    before = [a for a in reached if a <= ad_start]
    if before:
        r = post.readings[before[-1]]
        value = r.organic if r.organic is not None else r.shown
        return judge(value, value, before[-1], "earned")
    # No reading before the ad began. Fall back on what is left after taking the ad's views out.
    span = earned_views(post)
    if span is None:
        return cannot("No reading before the ad began, and the ad account has no view figure yet.")
    return judge(span[0], span[1], now, "earned")


def local(brand, ts):
    shifted = datetime.fromtimestamp(ts + brand["meta"]["utc_offset_hours"] * 3600, UTC)
    return f"{shifted:%a %d %b %H:%M}"


def describe(db, brand, post, choice):
    # Files that disagree give no split at all: a clipped zero would read as a measurement.
    fault = None if post.deleted else files_fault(post)
    span = None if post.deleted or fault else earned_views(post)
    copies = [a.views or 0 for a in post.ads if a.uses == "copy"]
    starts = [(a.start - post.created) / 3600 for a in post_ads(post)]
    return {
        "id": post.id, "network": post.network, "title": post.title, "format": post.format,
        "posted_local": local(brand, post.created), "deleted": post.deleted,
        "shown": post.shown, "organic": post.organic,
        "earned_low": span[0] if span else None, "earned_high": span[1] if span else None,
        "bought": None if post.deleted else bought_views(post),
        "bought_share": None if post.deleted or fault else bought_share(post),
        "copy_ad_views": sum(copies), "ad_start_h": min(starts) if starts else None,
        **verdict(db, brand, post, choice),
    }


def sort_week(brand, choice, db=None):
    if choice not in CHOICES:
        raise ValueError("unknown choice")
    db = db or database(brand)
    week = sorted((p for p in brand["posts"].values() if p.set == "week"), key=lambda p: p.id)
    return [describe(db, brand, p, choice) for p in week]
