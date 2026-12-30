"""The old recommender, the two-stage one that replaces it, the offline comparison, the gates and the A/B reading."""
import math
import random
import time
from functools import lru_cache

from .world import GENRES, build

K = 10
FEATURES = ["co_read", "long_taste", "today_taste", "friends", "club", "popularity"]
SEGMENTS = ["active", "lapsed", "new"]
FAULTS = {
    "none": "Everything healthy",
    "stale_features": "Today's reading stops reaching serving (training saw it, serving does not)",
    "social_empty": "Friends and club features come back empty from the feature store",
    "index_partial": "The retrieval index was rebuilt with only half of the catalogue",
}
FLOOR_GAIN = 0.01
SKEW_LIMIT = 0.5
STAGES = [0, 5, 25, 100]
P95_BUDGET_MS = 50.0

W = build()
TRAIN = [r for r in W.readers if r.id % 2 == 0]
TEST = [r for r in W.readers if r.id % 2 == 1]


def _co_matrix():
    co: dict[int, dict[int, float]] = {}
    count: dict[int, int] = {}
    for r in W.readers:
        for a in r.past:
            count[a] = count.get(a, 0) + 1
            for b in r.past:
                if a != b:
                    row = co.setdefault(a, {})
                    row[b] = row.get(b, 0) + 1
    return {a: {b: v / math.sqrt(count[a] * count[b]) for b, v in row.items()} for a, row in co.items()}, count


CO, COUNT = _co_matrix()
TOP = sorted(COUNT, key=lambda b: -COUNT[b])


def _co_scores(history):
    out: dict[int, float] = {}
    for a in history:
        for b, v in CO.get(a, {}).items():
            out[b] = out.get(b, 0.0) + v
    return out


def old_list(r):
    """Nightly collaborative filtering: no past reading, no list."""
    s = _co_scores(r.past)
    seen = set(r.past) | set(r.today)
    return sorted((b for b in s if b not in seen), key=lambda b: (-s[b], b))[:K]


def _taste(history):
    v = [0.0] * len(GENRES)
    for b in history:
        v[W.books[b]["genre"]] += 1 / len(history)
    return v


def candidates(r, social=True, realtime=True, fault="none"):
    """Stage one: a few hundred books cut to the ones worth ranking, each with its features."""
    today = r.today if realtime else []
    history = r.past + today
    co = _co_scores(history)
    top_co = max(co.values(), default=1.0)
    long_taste, today_taste = _taste(r.past), _taste(today)
    friends: dict[int, int] = {}
    club = set()
    if social:
        for f in r.friends:
            for b in W.readers[f].past + W.readers[f].today:
                friends[b] = friends.get(b, 0) + 1
        club = W.club_reads[r.club]

    pool = set(sorted(co, key=lambda b: (-co[b], b))[:40]) | set(TOP[:30]) | set(friends) | set(club)
    wanted = {g for g in range(len(GENRES)) if long_taste[g] >= 0.2 or today_taste[g] >= 0.4}
    for g in sorted(wanted):
        pool |= set([b for b in TOP if W.books[b]["genre"] == g][:14])
    pool -= set(r.past) | set(r.today)
    if fault == "index_partial":
        pool = {b for b in pool if b < len(W.books) // 2}

    top_count = COUNT[TOP[0]]
    out = {}
    for b in sorted(pool):
        g = W.books[b]["genre"]
        out[b] = [co.get(b, 0.0) / top_co, long_taste[g], today_taste[g], min(friends.get(b, 0), 3) / 3, 1.0 if b in club else 0.0, COUNT.get(b, 0) / top_count]
    return out


def _sigmoid(z):
    return 1 / (1 + math.exp(-max(-30.0, min(30.0, z))))


@lru_cache(maxsize=4)
def train(social=True, realtime=True, epochs=12, rate=0.3):
    """Stage two: logistic ranker fitted on half of the readers; the other half is kept for scoring."""
    rows = []
    for r in TRAIN:
        for b, x in candidates(r, social, realtime).items():
            rows.append((x, 1.0 if b in r.next else 0.0))
    rng = random.Random(3)
    w, bias = [0.0] * len(FEATURES), -3.0
    for _ in range(epochs):
        rng.shuffle(rows)
        for x, y in rows:
            err = _sigmoid(bias + sum(a * c for a, c in zip(w, x, strict=True))) - y
            step = rate * err * 0.2
            bias -= step
            w = [a - step * c for a, c in zip(w, x, strict=True)]
    means = [sum(x[i] for x, _ in rows) / len(rows) for i in range(len(FEATURES))]
    return tuple(w), bias, tuple(means)


def new_list(r, social=True, realtime=True, learned=True, fault="none"):
    weights, bias, _ = train(social, realtime)
    if not learned:
        weights, bias = (1.0, 1.0, 1.0, 1.0, 1.0, 1.0), 0.0
    serve_social = social and fault != "social_empty"
    serve_rt = realtime and fault != "stale_features"
    cand = candidates(r, serve_social, serve_rt, fault)
    score = {b: bias + sum(a * c for a, c in zip(weights, x, strict=True)) for b, x in cand.items()}
    best = sorted(score, key=lambda b: (-score[b], b))[:K]
    return best, cand, weights


def _measure(lists, readers):
    n = len(readers)
    return {
        "readers": n,
        "recall": sum(len(set(lists[r.id]) & r.next) / len(r.next) for r in readers) / n,
        "hit": sum(1 for r in readers if set(lists[r.id]) & r.next) / n,
        "served": sum(1 for r in readers if lists[r.id]) / n,
        "coverage": len({b for r in readers for b in lists[r.id]}) / len(W.books),
    }


def _skew(social, realtime, fault):
    """Each feature's mean in serving against its mean in training."""
    _, _, trained = train(social, realtime)
    rows = []
    for r in TEST:
        rows += new_list(r, social, realtime, True, fault)[1].values()
    out = []
    for i, name in enumerate(FEATURES):
        now = sum(x[i] for x in rows) / len(rows) if rows else 0.0
        shift = abs(now - trained[i]) / trained[i] if trained[i] > 0.01 else 0.0
        out.append({"feature": name, "training": trained[i], "serving": now, "shift": shift, "ok": shift <= SKEW_LIMIT})
    return out


@lru_cache(maxsize=64)
def review(social=True, realtime=True, learned=True, fault="none"):
    """Runs the new recommender beside the old one on the held-back readers and decides, per reader group, what may ship."""
    if fault not in FAULTS:
        raise ValueError(f"unknown fault: {fault}")
    old = {r.id: old_list(r) for r in TEST}
    new, ms = {}, []
    train(social, realtime)
    for r in TEST:
        t = time.perf_counter()
        new[r.id] = new_list(r, social, realtime, learned, fault)[0]
        ms.append((time.perf_counter() - t) * 1000)
    p95 = sorted(ms)[int(len(ms) * 0.95)]
    skew = _skew(social, realtime, fault)
    skewed = [s["feature"] for s in skew if not s["ok"]]

    groups = []
    for seg in SEGMENTS:
        readers = [r for r in TEST if r.segment == seg]
        o, n = _measure(old, readers), _measure(new, readers)
        gates = [
            {"name": "Finds more of what they read next", "ok": n["recall"] >= o["recall"] + FLOOR_GAIN, "seen": f"recall@{K} {o['recall']:.1%} old, {n['recall']:.1%} new"},
            {"name": "Every reader gets a list", "ok": n["served"] >= 0.999, "seen": f"{n['served']:.0%} served"},
            {"name": "Serving features match training", "ok": not skewed, "seen": "matched" if not skewed else "shifted: " + ", ".join(skewed)},
            {"name": "Retrieval index holds every book", "ok": fault != "index_partial", "seen": "half the books are missing" if fault == "index_partial" else f"{len(W.books)} of {len(W.books)}"},
            {"name": f"p95 under {P95_BUDGET_MS:.0f} ms", "ok": p95 <= P95_BUDGET_MS, "seen": f"{p95:.1f} ms on this server"},
        ]
        passed = all(g["ok"] for g in gates)
        groups.append({"segment": seg, "old": o, "new": n, "gates": gates, "pass": passed,
                       "decision": "May take traffic, old stays as fallback" if passed else "Keep the old recommender for this group"})
    return {"groups": groups, "skew": skew, "p95_ms": p95, "weights": dict(zip(FEATURES, train(social, realtime)[0], strict=True)), "fault": fault}


def rollout(shares, groups):
    """The share of each group on the new recommender: one step up while its gates pass, straight back to none when one fails."""
    out = {}
    for g in groups:
        now = shares.get(g["segment"], 0)
        if now not in STAGES:
            raise ValueError(f"share must be one of {STAGES}")
        if not g["pass"]:
            out[g["segment"]] = {"now": 0, "next": None, "rolled_back": now > 0}
        else:
            out[g["segment"]] = {"now": now, "next": next((s for s in STAGES if s > now), None), "rolled_back": False}
    return out


def reader(rid, social=True, realtime=True, learned=True, fault="none"):
    if not 0 <= rid < len(W.readers):
        raise ValueError("no such reader")
    r = W.readers[rid]
    new, cand, weights = new_list(r, social, realtime, learned, fault)

    def book(b, why):
        return {"title": W.books[b]["title"], "genre": GENRES[W.books[b]["genre"]], "read_next": b in r.next, "why": why}

    words = ["read together with your books", "matches your usual genres", "matches what you opened today", "on friends' shelves", "your book club is reading it", "popular now"]

    def why(b):
        parts = sorted(((weights[i] * cand[b][i], words[i]) for i in range(len(words))), reverse=True)
        return ", ".join(t for v, t in parts[:2] if v > 0.05) or "popular now"

    return {
        "name": r.name, "segment": r.segment, "likes": [GENRES[g] for g in sorted(set(r.likes))],
        "past": [W.books[b]["title"] for b in r.past], "today": [W.books[b]["title"] for b in r.today],
        "old": [book(b, "read together with your books") for b in old_list(r)],
        "new": [book(b, why(b)) for b in new],
    }


def examples():
    return {s: [r.id for r in TEST if r.segment == s][:4] for s in SEGMENTS}


def ab_read(users: int, base: float, lift: float):
    """Two-arm test: what `users` per arm can show for a click rate of `base` and a relative change of `lift`."""
    if not (100 <= users <= 5_000_000 and 0.001 <= base <= 0.9 and -0.5 <= lift <= 1.0 and base * (1 + lift) < 1):
        raise ValueError("users 100 to 5000000, base 0.001 to 0.9, lift -0.5 to 1.0")
    other = base * (1 + lift)
    se = math.sqrt(base * (1 - base) / users + other * (1 - other) / users)
    diff = other - base
    low, high = diff - 1.96 * se, diff + 1.96 * se
    need = None
    if diff:
        need = math.ceil((1.96 + 0.84) ** 2 * (base * (1 - base) + other * (1 - other)) / diff**2)
    if need and users < need:
        verdict = "Keep running: too few readers to decide, even if this gap looks real"
    elif low > 0:
        verdict = "Ship: the new arm is ahead and the interval stays above zero"
    elif high < 0:
        verdict = "Roll back: the new arm is behind"
    else:
        verdict = "No decision: the interval includes zero"
    return {"difference": diff, "low": low, "high": high, "needed_per_arm": need, "verdict": verdict}
