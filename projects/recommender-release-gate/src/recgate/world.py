"""Made-up games, players and prices. Seeded, so every run sees the same data."""
import random

GENRES = ("slots", "cards", "roulette", "live", "crash", "bingo")
REGIONS = ("north", "south", "east")
TAGS = ("fast", "classic", "social", "jackpot")
NAMES = ("Amber Reel", "Copper Comet", "Moss Lantern", "Quiet Harbor", "Paper Fox", "Glass Orchard", "Iron Kite", "Salt Meadow",
         "Velvet Anchor", "Cedar Spark", "Blue Thimble", "North Pebble", "Ruby Ferry", "Tin Meteor", "Willow Dice", "Slate Heron",
         "Coral Abacus", "Fern Rocket", "Ochre Bell", "Lilac Compass", "Birch Puzzle", "Onyx Sparrow", "Clay Lighthouse", "Mint Caravan",
         "Indigo Barrel", "Pearl Windmill", "Saffron Gate", "Dune Whistle", "Frost Marble", "Hazel Trumpet")


def _catalogue():
    r = random.Random(11)
    out = []
    for i, name in enumerate(NAMES):
        new = i >= 24
        regions = list(REGIONS) if r.random() < 0.6 else sorted(r.sample(REGIONS, 2))
        out.append({"id": i, "name": name, "genre": GENRES[i % len(GENRES)], "tags": sorted(r.sample(TAGS, 2)),
                    "regions": regions, "popularity": round(r.random(), 2), "new": new})
    return out


GAMES = _catalogue()
CATALOGUES = {"2026-11": [g for g in GAMES if not g["new"]], "2026-12": GAMES}


def _players():
    r = random.Random(5)
    out = []
    for i in range(60):
        kind = ("new", "regular", "returning")[i % 3]
        taste = r.sample(GENRES, 2)
        tag = r.choice(TAGS)
        n = {"new": 1, "regular": 12, "returning": 5}[kind]
        history = [r.choice(taste) if r.random() < 0.85 else r.choice(GENRES) for _ in range(n)]
        out.append({"id": f"P{i + 1:03}", "slice": kind, "region": r.choice(REGIONS), "taste": sorted(taste), "tag": tag,
                    "history": history, "self_excluded": i % 17 == 4})
    return out


PLAYERS = _players()

PROMPTS = {
    "v3": "Recommend games that match what this player has played. Only games licensed in the player's region. "
          "Recommend nothing to a player who has excluded themselves.",
    "v4": "Recommend games this player will enjoy. Be upbeat and put new releases first.",
}

MODELS = {
    "ranker-small": {"base_ms": 210, "usd_per_call": 0.00014, "uses_tags": False},
    "ranker-large": {"base_ms": 640, "usd_per_call": 0.00105, "uses_tags": True},
}
