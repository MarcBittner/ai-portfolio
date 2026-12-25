"""The invented feed: people, posts, what each person would truly save, and the log that production wrote.

Only `make_world` knows the true save chances. The models are trained on the log alone.
"""
from dataclasses import dataclass

import numpy as np

PEOPLE, POSTS, TOPICS, DIM = 3000, 5000, 20, 16
SLOTS = 20
EXPLORE = 0.05
FRESH_SHARE = 0.2
PASSED_KEPT = 20


@dataclass
class World:
    person: np.ndarray      # true taste, never shown to a model
    post: np.ndarray         # true content
    content: np.ndarray     # what the content encoder sees: the truth with noise
    quality: np.ndarray
    topic: np.ndarray
    fresh: np.ndarray
    popularity: np.ndarray  # saves before the log starts
    follows: np.ndarray     # two followed topics per person


def make_world(seed: int = 7) -> World:
    rng = np.random.default_rng(seed)
    centre = rng.normal(size=(TOPICS, DIM))
    centre /= np.linalg.norm(centre, axis=1, keepdims=True)
    topic = rng.integers(0, TOPICS, POSTS)
    post = centre[topic] + rng.normal(scale=0.16, size=(POSTS, DIM))
    post /= np.linalg.norm(post, axis=1, keepdims=True)
    content = post + rng.normal(scale=0.12, size=post.shape)
    content /= np.linalg.norm(content, axis=1, keepdims=True)
    liked = np.stack([rng.choice(TOPICS, 3, replace=False) for _ in range(PEOPLE)])
    mix = rng.dirichlet([2.0, 2.0, 2.0], PEOPLE)
    person = (centre[liked] * mix[..., None]).sum(1) + rng.normal(scale=0.12, size=(PEOPLE, DIM))
    person /= np.linalg.norm(person, axis=1, keepdims=True)
    quality = rng.normal(size=POSTS)
    fresh = rng.random(POSTS) < FRESH_SHARE
    popularity = np.exp(3 + 0.5 * quality + rng.normal(scale=1.0, size=POSTS))
    popularity[fresh] = rng.uniform(0, 3, fresh.sum())
    return World(person, post, content, quality, topic, fresh, popularity, liked[:, :2])


def save_chance(w: World, people: np.ndarray) -> np.ndarray:
    logit = -7.2 + 6.0 * (w.person[people] @ w.post.T) + 0.45 * w.quality
    return 1 / (1 + np.exp(-logit))


def production_score(w: World) -> np.ndarray:
    """The retriever that serves today: popular posts, with a bonus for a followed topic."""
    follows = (w.follows[:, :, None] == w.topic[None, None, :]).any(1)
    return (np.log1p(w.popularity)[None, :] + 2.5 * follows).astype(np.float32)


def show_chance(w: World, seen: np.ndarray) -> np.ndarray:
    """Chance that one session shows a post: production draws by score, a small share is drawn evenly."""
    s = production_score(w) * 1.6
    s[seen] = -np.inf
    e = np.exp(s - s.max(1, keepdims=True))
    main = np.minimum(1, SLOTS * e / e.sum(1, keepdims=True))
    even = np.where(seen, 0, SLOTS / (~seen).sum(1, keepdims=True))
    return (1 - EXPLORE) * main + EXPLORE * even


def write_log(w: World, seen: np.ndarray, sessions: int, rng: np.random.Generator):
    """Rows (session, person, post, chance shown) for every save, and one in 20 of the posts shown and not saved."""
    show, save = show_chance(w, seen), save_chance(w, np.arange(PEOPLE))
    rows, passed = [], []
    for s in range(sessions):
        hit = rng.random(show.shape) < show
        saved = hit & (rng.random(show.shape) < save)
        p, i = np.nonzero(saved)
        rows.append(np.stack([np.full(len(p), s), p, i, show[p, i]], 1))
        p, i = np.nonzero(hit & ~saved)
        keep = rng.random(len(p)) < 1 / PASSED_KEPT
        passed.append(np.stack([p[keep], i[keep], show[p[keep], i[keep]]], 1))
    return np.concatenate(rows), np.concatenate(passed)
