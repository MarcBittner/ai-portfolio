"""From the exports to weekly figures: who is a person, what is a search, what is a sale."""

import csv
import datetime as dt
import gzip
import io
import json

from . import model
from .past import DATA

CHILD = "under_18"
WORD = "shoelaces"
SAME_CLIP_BITS = 6
RECENT = 4


def read_csv(name, data=DATA):
    raw = (data / name).read_bytes()
    if name.endswith(".gz"):
        raw = gzip.decompress(raw)
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
    for r in rows:
        for key in ("week", "arrived"):
            if key in r:
                r[key] = dt.date.fromisoformat(r[key])
    return rows


def read_trends(data=DATA):
    return json.loads((data / "trends.json").read_text(encoding="utf-8"))


def read_posts(data=DATA):
    """Posts from children's accounts are dropped here and reach nothing else."""
    return [p for p in read_csv("posts.csv.gz", data) if p["age_band"] != CHILD]


def tag_map(trends):
    return {tag: t["id"] for t in trends for tag in t["tags"]}


def untagged(trends, posts):
    known = tag_map(trends)
    return sorted((p for p in posts if p["tag"] not in known), key=lambda p: p["post"])


def recorded(name, data=DATA):
    path = data / "model" / f"{name}_answer.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def placements(trends, posts, data=DATA):
    """Post id to trend: by tag where the tag is known, else as the model read it."""
    known = tag_map(trends)
    asked = {p["post"] for p in untagged(trends, posts)}
    out = model.checked_placements(recorded("placement", data), asked, set(known.values()))
    out.update({p["post"]: known[p["tag"]] for p in posts if p["tag"] in known})
    return out


def samples(trends, posts, placed, each=12):
    """A few posts per trend for the model to write from: the read ones first, then varied texts."""
    known = tag_map(trends)
    out = {t["id"]: [] for t in trends}
    seen = set()
    for p in sorted(posts, key=lambda p: (p["tag"] in known, p["post"])):
        tid = placed.get(p["post"])
        if tid and len(out[tid]) < each and (tid, p["text"]) not in seen and not p["declared_deal"]:
            seen.add((tid, p["text"]))
            out[tid].append(p)
    return out


class _Groups:
    def __init__(self):
        self.parent = {}

    def find(self, x):
        root = self.parent.setdefault(x, x)
        while root != self.parent[root]:
            root = self.parent[root]
        self.parent[x] = root
        return root

    def join(self, a, b):
        self.parent[self.find(a)] = self.find(b)


def voices(posts) -> dict:
    """Post id to voice. One voice: one account, near copies of one clip, or accounts that only
    repost each other."""
    groups = _Groups()
    leaders, bands = {}, {}
    only_reposts = {}
    for p in posts:
        only_reposts[p["account"]] = only_reposts.get(p["account"], True) and bool(p["repost_of"])
    for p in posts:
        account = ("account", p["account"])
        clip = int(p["clip"], 16)
        if clip not in leaders:
            # Seven bands: two clips at most six bits apart share at least one of them.
            keys = [(i, (clip >> (i * 9)) & 0x1FF) for i in range(SAME_CLIP_BITS + 1)]
            near = next((c for k in keys for c in bands.get(k, ())
                         if (c ^ clip).bit_count() <= SAME_CLIP_BITS), None)
            leaders[clip] = near if near is not None else clip
            if near is None:
                for k in keys:
                    bands.setdefault(k, []).append(clip)
        groups.join(account, ("clip", leaders[clip]))
        if p["repost_of"] and only_reposts[p["account"]]:
            groups.join(account, ("account", p["repost_of"]))
    return {p["post"]: groups.find(("account", p["account"])) for p in posts}


def weekly_posts(posts, site, year_weeks):
    """People (not posts) in each week of this year, beside the same week a year earlier."""
    who = voices([p for p in posts if not p["declared_deal"]])
    per_week = {}
    for p in posts:
        if not p["declared_deal"]:
            per_week.setdefault(p["week"], set()).add(who[p["post"]])
    rows = []
    for week in year_weeks:
        last = week - dt.timedelta(weeks=52)
        rows.append({"week": week, "arrived": site[week]["arrived"],
                     "people": len(per_week.get(week, ())),
                     "site": int(site[week]["people_posting_on_all_subjects"]),
                     "ly_people": len(per_week.get(last, ())),
                     "ly_site": int(site[last]["people_posting_on_all_subjects"])})
    return rows


def weekly_search(rows, term):
    by_week = {}
    for r in rows:
        value = by_week.setdefault(r["week"], {"week": r["week"], "arrived": r["arrived"]})
        value["trend" if r["term"] == term else "word"] = int(r["value_0_to_100"])
    return [by_week[w] for w in sorted(by_week)]


def weekly_sales(rows):
    """Units a store a week: normal price, shelf not empty, stores that had the item before."""
    weeks = sorted({r["week"] for r in rows})
    if len(weeks) < 2 * RECENT:
        return [], {}
    recent, before = set(weeks[-RECENT:]), set(weeks[-2 * RECENT:-RECENT])
    first = {}
    for r in sorted(rows, key=lambda r: r["week"]):
        first.setdefault(r["store"], r["week"])
    # A store that got the item after the export began has its first delivery in that week.
    opening = {s: w for s, w in first.items() if w > weeks[0]}
    had = lambda span: {r["store"] for r in rows if r["week"] in span  # noqa: E731
                        and r["week"] != opening.get(r["store"])}
    stores = had(recent) & had(before)
    left_out = {"price_cut": 0, "empty_shelf": 0, "new_store": len({r["store"] for r in rows}
                                                                   - stores)}
    # What a plain sum of the export would have said, kept to explain a jump that was not demand.
    total = lambda span: sum(int(r["units"]) for r in rows if r["week"] in span)  # noqa: E731
    left_out["plain_growth"] = total(recent) / max(1, total(before))
    out = []
    for week in weeks:
        units = []
        for r in rows:
            if r["week"] != week or r["store"] not in stores or week == opening.get(r["store"]):
                continue
            if int(r["price_cents"]) < int(r["usual_price_cents"]):
                left_out["price_cut"] += 1
            elif r["in_stock"] != "1":
                left_out["empty_shelf"] += 1
            else:
                units.append(int(r["units"]))
        if units:
            arrived = max(r["arrived"] for r in rows if r["week"] == week)
            out.append({"week": week, "arrived": arrived, "units": sum(units) / len(units)})
    return out, left_out
