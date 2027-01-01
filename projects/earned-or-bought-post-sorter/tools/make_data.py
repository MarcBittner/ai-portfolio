"""Makes the invented files from the case list and the week below. Reads no `answer` column."""
import csv
import json
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGES = (6, 12, 24, 48, 72, 96, 120, 144, 168)
CURVE = dict(zip(AGES, (.30, .45, .62, .78, .86, .92, .95, .98, 1.0), strict=True))
BASE = {"tiktok": 180_000, "instagram": 24_000, "facebook": 8_000, "linkedin": 2_200}
RATE = {"tiktok": 8.0, "instagram": 15.0, "facebook": 5.0, "linkedin": 6.0}
PLAIN = {"tiktok": "video", "instagram": "reel", "facebook": "video", "linkedin": "video"}
AD_LENGTH_H = 72


def when(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def spec(key, network, created, organic=1.0, late=1.0, ad_hour=None, ad=0.0, shares=1.0, special="",
         fmt=None, title=""):
    return {"id": key, "network": network, "created": created, "organic": organic, "late": late,
            "ad_hour": ad_hour, "ad": ad, "shares": shares, "special": special,
            "format": fmt or PLAIN[network], "title": title or f"Older post {key}"}


def reading(p, age):
    """What the network and the ad account would show for post `p` at `age` hours."""
    net = p["network"]
    organic = BASE[net] * p["organic"] * CURVE[age]
    if p["late"] > 1 and age >= 96:
        organic *= p["late"]
    ad = 0.0
    if p["ad_hour"] is not None and age > p["ad_hour"]:
        ad = BASE[net] * p["ad"] * min(1.0, (age - p["ad_hour"]) / AD_LENGTH_H)
    in_post = 0.0 if p["special"] == "copy" else ad
    rate = RATE[net] * p["shares"] / 1000
    # Instagram's share and save counts are organic; elsewhere bought views add a few shares.
    engaged = organic * rate + (0 if net == "instagram" else in_post * rate * 0.2)
    saves = round(engaged * 0.55) if net == "instagram" else None
    out = {"age_h": age, "views": round(organic), "total": None, "ad": round(ad),
           "shares": round(engaged) - (saves or 0), "saves": saves, "likes": round(organic * rate * 6)}
    if net == "tiktok":
        # The post's one number is taken to include replays of the ad, which the ad account leaves out.
        out["views"], out["total"] = None, round(organic + in_post * 1.08)
    elif net == "facebook":
        out["total"] = round(organic) + round(in_post)
    elif net == "instagram" and p["login"] and p["special"] != "no_paid_report":
        out["total"] = round(organic) + round(in_post)
    return out


def iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S+0000")


def write_set(folder, posts, as_of, login):
    folder.mkdir(parents=True, exist_ok=True)
    tiktok, instagram, facebook, li_posts, li_stats = [], [], [], [], []
    ads = {"tiktok": [], "instagram": [], "facebook": [], "linkedin": []}
    rows = []
    for p in posts:
        p["login"] = login
        age = (as_of - p["created"]).total_seconds() / 3600
        reached = [a for a in AGES if a <= age] or [AGES[0]]
        now = reading(p, reached[-1])
        deleted = p["special"] == "deleted"
        for a in (reached[:-2] or reached[:1]) if deleted else reached:
            r = reading(p, a)
            rows.append([p["id"], a, r["views"], r["total"], r["shares"], r["saves"]])
        gone = {"error": {"code": 100, "message": "Object does not exist"}}
        net = p["network"]
        if net == "tiktok":
            item = {"id": p["id"], "create_time": int(p["created"].timestamp()), "video_description": p["title"]}
            item |= gone if deleted else {"view_count": now["total"], "like_count": now["likes"],
                                          "share_count": now["shares"]}
            tiktok.append(item)
        elif net == "instagram":
            item = {"id": p["id"], "timestamp": iso(p["created"]), "media_product_type": p["format"].upper(),
                    "caption": p["title"]}
            data = [("views", now["views"]), ("total_views", now["total"]), ("shares", now["shares"]),
                    ("saved", now["saves"]), ("likes", now["likes"])]
            item |= gone if deleted else {"insights": {"data": [
                {"name": n, "period": "lifetime", "values": [{"value": v}]} for n, v in data if v is not None]}}
            instagram.append(item)
        elif net == "facebook":
            item = {"id": p["id"], "created_time": iso(p["created"]), "type": p["format"], "message": p["title"]}
            item |= gone if deleted else {
                "shares": {"count": now["shares"]},
                "insights": {"data": [{"name": "post_media_view", "period": "lifetime", "values": [
                    {"value": now["views"], "is_from_ads": "0"},
                    {"value": now["total"] - now["views"], "is_from_ads": "1"}]}]}}
            facebook.append(item)
        else:
            urn = f"urn:li:share:{p['id']}"
            li_posts.append({"id": urn, "createdAt": int(p["created"].timestamp() * 1000),
                             "commentary": p["title"], "mediaType": p["format"]})
            if not deleted:
                li_stats.append({"share": urn, "totalShareStatistics": {
                    "impressionCount": now["views"], "shareCount": now["shares"], "likeCount": now["likes"]}})
        if p["ad_hour"] is None:
            continue
        start = p["created"] + timedelta(hours=p["ad_hour"])
        uses = "copy" if p["special"] == "copy" else "post"
        shown = now["total"] or now["views"]
        views = round(shown * 1.3) if p["special"] == "stale" else now["ad"]
        if p["special"] == "no_paid_report":
            views = None
        ads[net].append({"post": p["id"], "uses": uses, "start": start, "views": views})

    def save(name, body):
        (folder / name).write_text(json.dumps(body, indent=1) + "\n")

    save("tiktok_videos.json", {"data": {"videos": tiktok}, "error": {"code": "ok"}})
    save("instagram_media.json", {"data": instagram})
    save("facebook_posts.json", {"data": facebook})
    save("linkedin_posts.json", {"elements": li_posts})
    save("linkedin_statistics.json", {"elements": li_stats})
    save("tiktok_ads.json", {"code": 0, "data": {"list": [
        {"ad": {"tiktok_item_id": a["post"], "creative_uses": a["uses"],
                "schedule_start_time": a["start"].strftime("%Y-%m-%d %H:%M:%S")},
         "metrics": {} if a["views"] is None else {"video_play_actions": str(a["views"])}}
        for a in ads["tiktok"]]}})
    for net in ("instagram", "facebook"):
        save(f"{net}_ads.json", {"data": [
            {"post_id": a["post"], "creative_uses": a["uses"], "start_time": iso(a["start"])}
            | ({} if a["views"] is None else {"impressions": str(a["views"])}) for a in ads[net]]})
    save("linkedin_ads.json", {"elements": [
        {"share": f"urn:li:share:{a['post']}", "creativeUses": a["uses"],
         "startAt": int(a["start"].timestamp() * 1000)}
        | ({} if a["views"] is None else {"impressions": a["views"]}) for a in ads["linkedin"]]})
    with (folder / "readings.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["post_id", "age_h", "views", "total_views", "shares", "saves"])
        out.writerows(rows)


def history(network, count, start, tag, rng):
    for n in range(count):
        boosted = rng.random() < 0.1
        yield spec(f"bg-{network[0]}{tag}{n:02}", network, start + timedelta(days=n * 1.5, hours=rng.randrange(8)),
                   organic=math.exp(rng.gauss(0, 0.3)), shares=math.exp(rng.gauss(0, 0.25)),
                   ad_hour=rng.choice((26, 50, 80)) if boosted else None, ad=rng.uniform(1, 3) if boosted else 0)


def older_posts():
    rng = random.Random(7)
    posts = []
    for net in BASE:
        posts += history(net, 36, when("2026-06-01T15:00:00"), "a", rng)
        posts += history(net, 30, when("2026-10-20T15:00:00"), "b", rng)
    nets = {"t": "tiktok", "i": "instagram", "f": "facebook", "l": "linkedin"}
    seen = dict.fromkeys(nets, 0)
    with (ROOT / "cases" / "older_cases.csv").open() as f:
        for row in csv.DictReader(f):
            letter = row["id"][0]
            seen[letter] += 1
            created = when("2026-08-01T16:00:00") + timedelta(days=seen[letter] * 2.5)
            posts.append(spec(row["id"], nets[letter], created, float(row["organic"]), float(row["late"]),
                              int(row["ad_hour"]) if row["ad_hour"] else None, float(row["ad"] or 0),
                              float(row["shares"]), row["special"], row["format"]))
    return posts


def week_posts():
    def at(text):
        return when(f"2026-12-{text}:00")

    return [
        spec("w01", "tiktok", at("22T18:00"), 0.75, ad_hour=26, ad=6.0, shares=0.7,
             title="New flavour drop: maple oat bites"),
        spec("w02", "tiktok", at("21T17:00"), 2.6, ad_hour=74, ad=3.1, shares=1.9,
             title="Oat bar vs the 3 pm slump"),
        spec("w03", "tiktok", at("23T19:00"), 0.5, shares=1.0, title="Desk drawer restock"),
        spec("w04", "tiktok", at("24T17:00"), 0.7, ad_hour=50, ad=1.0, special="stale",
             title="Gift box unboxing"),
        spec("w05", "instagram", at("22T20:00"), 3.1, shares=2.3, title="Pack a lunchbox with us"),
        spec("w06", "instagram", at("23T18:00"), 1.1, ad_hour=30, ad=2.5, shares=0.9, special="no_paid_report",
             title="Holiday snack board"),
        spec("w07", "instagram", at("23T19:30"), 1.3, title="Desk drawer restock"),
        spec("w08", "facebook", at("21T19:00"), 1.0, special="deleted", title="Giveaway: a year of oat bites"),
        spec("w09", "facebook", at("22T17:00"), 1.2, ad_hour=30, ad=5.0, special="copy",
             title="Meet the oat farm"),
        spec("w10", "facebook", at("24T18:00"), 0.9, ad_hour=0, ad=4.0, title="Last order day for holiday boxes"),
        spec("w11", "linkedin", at("22T16:00"), 4.1, shares=2.7, title="What our oat farmers taught us this year"),
        spec("w12", "linkedin", at("28T07:40"), 1.0, title="Thank you to our team"),
    ]


def main(out=ROOT / "data" / "oat"):
    as_of = when("2026-12-28T17:00:00")
    write_set(out / "older", older_posts(), as_of, login=True)
    write_set(out / "week", week_posts(), as_of, login=False)
    (out / "brand.json").write_text(json.dumps(
        {"brand": "an invented oat snack", "as_of": "2026-12-28T17:00:00+00:00", "utc_offset_hours": -8,
         "week_start": "2026-12-21", "week_end": "2026-12-27"}, indent=1) + "\n")


if __name__ == "__main__":
    main()
