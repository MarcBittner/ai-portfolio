"""A blend of four signals, and its check on a week it has not seen."""

import math
import random
from functools import lru_cache

from .world import GAMES, PLAYERS, WEEKS

SIGNALS = ["popular", "played_together", "taste", "trending"]
WHY = {"popular": "many players try it", "played_together": "players of your games also play it", "taste": "same kind or theme as your games", "trending": "picked up in the last two weeks"}
BASELINE = (1.0, 0.0, 0.0, 0.0)
K = 5


def _scale(values):
    top = max(values) or 1
    return [v / top for v in values]


@lru_cache(maxsize=4)
def _stats(last_week):
    n = len(GAMES)
    count, recent = [0] * n, [0] * n
    together = [[0] * n for _ in range(n)]
    for p in PLAYERS:
        mine = [g for w, g in p["plays"] if w <= last_week]
        for w, g in p["plays"]:
            if w <= last_week:
                count[g] += 1
                recent[g] += w > last_week - 2
        for a in mine:
            for b in mine:
                if a != b:
                    together[a][b] += 1
    return _scale(count), _scale([r / (c + 3) for r, c in zip(recent, count, strict=True)]), together, count


def signals(player, last_week):
    """Per signal, one value in 0..1 per game."""
    pop, trend, together, count = _stats(last_week)
    mine = [g for w, g in player["plays"] if w <= last_week]
    n = len(GAMES)
    co = _scale([sum(together[a][g] / math.sqrt(count[a] * count[g] or 1) for a in mine) for g in range(n)])
    taste = _scale([sum((GAMES[a]["kind"] == GAMES[g]["kind"]) + 0.6 * (GAMES[a]["theme"] == GAMES[g]["theme"]) for a in mine) for g in range(n)])
    return [pop, co, taste, trend]


def rank(player, weights, last_week=WEEKS - 1):
    """[(game id, score, strongest signal)] for games the player has not played, best first."""
    sig = signals(player, last_week)
    seen = {g for w, g in player["plays"] if w <= last_week}
    out = []
    for g in range(len(GAMES)):
        if g in seen:
            continue
        parts = [w * s[g] for w, s in zip(weights, sig, strict=True)]
        total = sum(parts)
        why = SIGNALS[parts.index(max(parts))] if total else "popular"
        out.append((g, total + 1e-6 * sig[0][g], why))
    return sorted(out, key=lambda x: (-x[1], x[0]))


def ndcg(ranked, truth, k=K):
    got = sum(1 / math.log2(i + 2) for i, g in enumerate(ranked[:k]) if g in truth)
    best = sum(1 / math.log2(i + 2) for i in range(min(k, len(truth))))
    return got / best


def _mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def evaluate(weights):
    """Weeks 1-7 train, week 8 is held out. Candidate against the popularity list, player by player."""
    rows = []
    for p in PLAYERS:
        truth = {g for w, g in p["plays"] if w == WEEKS}
        if not truth:
            continue
        cand = [g for g, _, _ in rank(p, weights)]
        base = [g for g, _, _ in rank(p, BASELINE)]
        rows.append({"player": p["id"], "segment": p["segment"], "cand": ndcg(cand, truth), "base": ndcg(base, truth),
                     "hit": bool(truth & set(cand[:K])), "base_hit": bool(truth & set(base[:K])),
                     "shown": cand[:K], "played": sorted(truth)})
    diffs = [r["cand"] - r["base"] for r in rows]
    rng = random.Random(5)
    boots = sorted(_mean(rng.choices(diffs, k=len(diffs))) for _ in range(600))
    low, high = boots[15], boots[584]
    groups = []
    for seg in ["new", "casual", "regular"]:
        part = [r for r in rows if r["segment"] == seg]
        groups.append({"group": seg, "players": len(part), "candidate": _mean([r["cand"] for r in part]), "popular": _mean([r["base"] for r in part])})
    shown = {g for r in rows for g in r["shown"]}
    worse = sorted(rows, key=lambda r: (r["cand"] - r["base"], r["player"]))[:4]
    return {
        "players": len(rows),
        "candidate": {"ndcg": _mean([r["cand"] for r in rows]), "hit": _mean([r["hit"] for r in rows]), "games_shown": len(shown)},
        "popular": {"ndcg": _mean([r["base"] for r in rows]), "hit": _mean([r["base_hit"] for r in rows])},
        "games_total": len(GAMES),
        "difference": {"mean": _mean(diffs), "low": low, "high": high},
        "verdict": "better" if low > 0 else "worse" if high < 0 else "unclear",
        "groups": groups,
        "misses": [{"player": r["player"], "segment": r["segment"], "shown": [GAMES[g]["name"] for g in r["shown"]],
                    "played": [GAMES[g]["name"] for g in r["played"]]} for r in worse if r["cand"] < r["base"]],
    }
