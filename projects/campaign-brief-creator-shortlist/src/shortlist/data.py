"""Makes the 400 made-up creators. Same seed, same creators, every time."""

import random

from .content import EVERYDAY, FLAGGED, NICHES, RIVAL
from .more_posts import MORE

SEED = 20261231
COUNT = 400
COUNTRIES = {"US": "United States", "GB": "United Kingdom", "CA": "Canada", "AU": "Australia", "DE": "Germany"}
_WITH_THE = {"US", "GB"}
_WEIGHTS = [60, 16, 10, 8, 6]
_FIRST = (
    "amber birch cedar clover copper dune ember fern flint harbor hazel indigo juniper lark linen maple "
    "marsh mint moss nettle olive pebble plum quill reed rowan saffron sage slate sorrel teal thistle willow"
).split()
_SECOND = (
    "acorn anchor badger beacon bramble brook comet cricket finch fox grove heron kettle lantern meadow "
    "otter parcel pocket puffin raven sparrow thimble toad wagon wren yarrow"
).split()


def make(count: int = COUNT, seed: int = SEED) -> list[dict]:
    rng = random.Random(seed)
    handles = rng.sample([f"{a}.{b}" for a in _FIRST for b in _SECOND], count)
    niches = [(topic, niche) for topic, group in NICHES.items() for niche in group]
    creators = []
    for i, handle in enumerate(handles):
        topic, niche = niches[i % len(niches)]
        followers = int(round(10 ** rng.uniform(3.7, 5.95), -2))
        fee = max(100, int(round(followers * rng.uniform(0.008, 0.022) / 50) * 50))
        home = rng.choices(list(COUNTRIES), _WEIGHTS)[0]
        share = rng.randint(34, 82)
        others = [c for c in COUNTRIES if c != home]
        audience = {home: share}
        left = 100 - share
        for code in rng.sample(others, 2):
            part = rng.randint(0, min(left, 28))
            audience[code] = part
            left -= part

        texts = rng.sample(NICHES[topic][niche], 4)
        sibling = rng.choice([n for n in NICHES[topic] if n != niche])
        texts += rng.sample(NICHES[topic][sibling], rng.randint(0, 2))
        topics = [topic]
        if rng.random() < 0.2:
            other_topic = rng.choice([t for t in NICHES if t != topic])
            other = rng.choice(list(NICHES[other_topic]))
            texts += rng.sample(NICHES[other_topic][other], 2)
            topics.append(other_topic)
        texts += rng.sample(EVERYDAY, 8 - len(texts) if len(texts) < 8 else 1)
        posts = [{"text": t, "flag": None} for t in texts]
        if rng.random() < 0.12:
            flag = rng.choice(list(FLAGGED))
            posts.append({"text": rng.choice(FLAGGED[flag]), "flag": flag})
        rng.shuffle(posts)
        for post in posts:
            post["days_ago"] = rng.randint(1, 180)
            post["views"] = int(followers * rng.uniform(0.15, 1.4))
            post["likes"] = int(post["views"] * rng.uniform(0.02, 0.11))

        paid = []
        for _ in range(rng.choice([0, 0, 1, 1, 2, 3])):
            category = RIVAL[topic] if rng.random() < 0.55 else rng.choice(list(RIVAL.values()))
            views = int(followers * rng.uniform(0.2, 1.1))
            paid.append(
                {
                    "category": category,
                    "months_ago": rng.randint(1, 18),
                    "views": views,
                    "engagements": int(views * rng.uniform(0.015, 0.09)),
                }
            )
        creators.append(
            {
                "handle": "@" + handle,
                "followers": followers,
                "fee": fee,
                "adults": rng.randint(62, 99),
                "audience": audience,
                "topics": topics,
                "niche": niche,
                "posts": posts,
                "paid": paid,
            }
        )
    _widen(creators, random.Random(seed + 1))
    return creators


def _widen(creators: list[dict], rng: random.Random) -> None:
    """Changes post wording only, with its own seed, so figures and the fitting lists in eval/ stay as they were."""
    for group in NICHES.values():
        for niche, texts in group.items():
            if niche not in MORE:
                continue
            pool, deck = texts + MORE[niche], []
            for c in creators:
                used: set[str] = set()
                for post in c["posts"]:
                    if post["text"] in texts:
                        if all(t in used for t in deck):
                            deck = rng.sample(pool, len(pool))
                        post["text"] = deck.pop(next(i for i, t in enumerate(deck) if t not in used))
                        used.add(post["text"])


def in_words(code: str) -> str:
    """The country as it reads inside a sentence."""
    return ("the " if code in _WITH_THE else "") + COUNTRIES[code]
