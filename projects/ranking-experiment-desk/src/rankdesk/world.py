"""Made-up players, games and eight weeks of play. Rankers see only the play log, never the hidden tastes."""

import math
import random

KINDS = ["slots", "live table", "crash", "cards"]
THEMES = ["egypt", "fruit", "space", "myth"]
NAMES = ["Sun Vault", "Cherry Run", "Orbit Spin", "Thunder Gate", "Pharaoh Deck", "Lemon Table", "Comet Crash", "Titan Cards",
         "Sand Dealer", "Berry Climb", "Nova Roulette", "Oracle Reels", "Scarab Climb", "Melon Poker", "Lunar Blackjack", "Hydra Crash",
         "Tomb Roulette", "Plum Reels", "Meteor Poker", "Phoenix Table", "Dune Poker", "Grape Dealer", "Star Reels", "Griffin Climb"]
WEEKS = 8


def _games():
    out = []
    for i, name in enumerate(NAMES):
        out.append({"id": i, "name": name, "kind": KINDS[(i + i // 4) % 4], "theme": THEMES[i % 4], "pull": 1.6 / (1 + 0.25 * i)})
    return out


GAMES = _games()


def _weights(player_taste):
    kind, theme = player_taste
    return [g["pull"] * math.exp(2.2 * (g["kind"] == kind) + 1.3 * (g["theme"] == theme)) for g in GAMES]


def draw(rng, weights, n, exclude=()):
    """n distinct games, without replacement, in proportion to weight."""
    pool = [i for i in range(len(weights)) if i not in exclude]
    got = []
    while pool and len(got) < n:
        i = rng.choices(pool, [weights[j] for j in pool])[0]
        pool.remove(i)
        got.append(i)
    return got


def build(n_players=600, seed=11):
    rng = random.Random(seed)
    players = []
    for p in range(n_players):
        taste = (rng.choice(KINDS), rng.choice(THEMES))
        segment = rng.choices(["new", "casual", "regular"], [2, 5, 3])[0]
        w = _weights(taste)
        plays, seen = [], set()
        for week in range(1, WEEKS + 1):
            n = {"new": int(week == 7 and rng.random() < 0.6), "casual": int(rng.random() < 0.55), "regular": 1 + (rng.random() < 0.6)}[segment]
            for g in draw(rng, w, n, seen):
                seen.add(g)
                plays.append((week, g))
        players.append({"id": f"P{p + 1:03d}", "taste": taste, "segment": segment, "plays": plays, "play_limit": rng.random() < 0.05})
    return players


PLAYERS = build()


def true_weights(player):
    return _weights(player["taste"])
