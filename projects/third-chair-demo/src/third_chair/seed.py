from __future__ import annotations

import random
from datetime import date, timedelta

SEED = 25
N_POSTS = 400
N_TRACKS = 60
START = date(2026, 11, 24)
DAYS = 5
SOURCE_SPLIT = {"clipstream": 160, "adshelf": 100, "vendorpulse": 140}

_A = ["Glass", "Paper", "Velvet", "Neon", "Slow", "Copper", "Midnight", "Salt", "Hollow", "Golden", "Static", "Winter",
      "Marble", "Paper", "Lunar", "Rust", "Silver", "Wild", "Quiet", "Amber"]
_B = ["Harbor", "Orchard", "Engine", "Weather", "Parade", "Signal", "Garden", "Tides", "Arcade", "Letters", "Mirror",
      "Season", "Skyline", "Radio", "Fever", "Postcard", "Kingdom", "Echo", "Carousel", "Machine"]
_ARTIST_A = ["The Quiet", "Pale", "Northern", "Tiny", "Lost", "Velvet", "Brass", "Little"]
_ARTIST_B = ["Lanterns", "Cartographers", "Foxes", "Ferries", "Tenants", "Magnets", "Orchards", "Sparrows"]
_LABELS = ["Kestrel Row Records", "Low Tide Music Group", "Fenwick & Vale Publishing", "Ninth Door Distribution"]
_BRANDS = ["brightloaf", "northpine", "cobalt-and-co", "tidewell", "pocketgrove", "marrowlane", "sunnyvale-sips",
           "quillfox", "ember-oak", "tallyho", "greenfig", "ravenscroft", "plumb-line", "oatmeal-club", "driftwood-do",
           "saltbox", "kilnworks", "mapleback", "harborlight", "fernhill", "copperkettle", "wrenfield", "stillwater",
           "juniper-yard"]
_BRAND_SUFFIX = ["_shop", "_official", "_goods", "_studio", "_co"]
_CREATOR_A = ["maya", "jo", "dev", "lena", "sam", "iris", "theo", "nova", "kit", "remy", "ada", "ezra"]
_CAPTIONS_UGC = ["trying this out on my commute", "{t} in my head all week", "day {n} of the vlog", "cooking dinner with {t}",
                 "sunday reset", "this part hits different", "pov: it's friday", "weekend dump", "no thoughts just {t}",
                 "morning routine", "gym playlist is sorted", "road trip pt {n}"]
_CAPTIONS_AD = ["new drop is live, tap the link", "our spring range just landed", "{n}% off this weekend only",
                "meet the new {b} collection", "free shipping all week", "limited run, once it's gone it's gone",
                "your new favourite, now in store"]
_NON_CATALOGUE = ["original sound", "city ambience", "voiceover {n}", "lofi beat {n}", "crowd noise", "stock jingle {n}"]
SOURCE_NAMES = {"clipstream": "ClipStream (short video)", "adshelf": "AdShelf (ad library)",
                "vendorpulse": "VendorPulse (paid data vendor)"}


def build(seed: int = SEED) -> dict:
    r = random.Random(seed)
    combos = [(a, b) for a in dict.fromkeys(_A) for b in _B]
    r.shuffle(combos)
    brands = [b + r.choice(_BRAND_SUFFIX) for b in _BRANDS]
    tracks = []
    for i, (a, b) in enumerate(combos[:N_TRACKS]):
        tracks.append({
            "track_id": f"T{i + 1:03d}",
            "title": f"{a} {b}",
            "artist": f"{r.choice(_ARTIST_A)} {r.choice(_ARTIST_B)}",
            "label": r.choice(_LABELS),
            "licensed_accounts": r.sample(brands, r.choice([0, 0, 1, 2])),
        })
    used = {t["title"] for t in tracks}
    decoys = [f"{a} {b}" for a, b in combos[N_TRACKS:] if f"{a} {b}" not in used][:24]
    creators = [f"{r.choice(_CREATOR_A)}.{r.choice(['makes', 'walks', 'daily', 'notes'])}{r.randint(2, 99)}" for _ in range(60)]

    posts: dict[str, list[dict]] = {}
    n = 0
    for src, count in SOURCE_SPLIT.items():
        ad_share = {"clipstream": 0.28, "adshelf": 1.0, "vendorpulse": 0.4}[src]
        rows = []
        for _ in range(count):
            n += 1
            is_ad = r.random() < ad_share
            roll = r.random()
            track = None
            if roll < 0.62:
                track = r.choice(tracks)
                title = track["title"]
                if r.random() < 0.22:
                    title = r.choice([title.lower(), f"{title} (sped up)", f"{title} - slowed", f"{title} (feat. kid arc)"])
                audio = title
            elif roll < 0.78:
                audio = r.choice(decoys)
            else:
                audio = r.choice(_NON_CATALOGUE).format(n=r.randint(1, 9))
            if is_ad:
                account = r.choice(brands)
                text = r.choice(_CAPTIONS_AD).format(n=r.choice([10, 15, 20, 30]), b=account.split("_")[0])
                if r.random() < 0.6:
                    text += " #ad" if r.random() < 0.6 else " #sponsored"
                cta = f"https://{account.split('_')[0]}.example/shop" if r.random() < 0.85 else ""
                paid = r.random() < 0.8
                impressions = r.randint(4_000, 400_000)
            else:
                account = r.choice(creators)
                text = r.choice(_CAPTIONS_UGC).format(t=(track or {"title": "this song"})["title"], n=r.randint(2, 40))
                cta = f"https://linktr.example/{account}" if r.random() < 0.12 else ""
                paid = r.random() < 0.04
                impressions = r.randint(300, 90_000)
            minute = r.randint(0, DAYS * 1440 - 1)
            rows.append({
                "post_id": f"p{n:04d}", "account": account, "text": text, "audio_title": audio,
                "posted_at": minute, "paid": paid, "cta": cta, "impressions": impressions,
                "truth_ad": is_ad, "truth_track": track["track_id"] if track else None,
            })
        rows.sort(key=lambda p: (p["posted_at"], p["post_id"]))
        for p in rows:
            m = p["posted_at"]
            p["day"] = m // 1440
            p["posted_at"] = f"{(START + timedelta(days=m // 1440)).isoformat()}T{m % 1440 // 60:02d}:{m % 60:02d}:00Z"
        posts[src] = rows
    return {"tracks": tracks, "posts": posts, "brands": brands}
