"""Learned weekly-menu ranking. It sees only order history and dish attributes, never the hidden tastes."""

import numpy as np
from sklearn.linear_model import LogisticRegression

from .data import CUISINES, PROTEINS, TAGS, World, attributes

FEATURES = ["cuisine history", "protein history", "diet-tag history", "spice match", "ordered before", "dish popularity"]
REASONS = ["you often order {cuisine}", "you often pick {protein}", "matches your diet picks", "spice level you like", "you ordered it before", "popular this month"]
_NC, _NP, _NT = len(CUISINES), len(PROTEINS), len(TAGS)


class Ranker:
    def __init__(self, world: World, train_weeks: range):
        self.world = world
        self.attrs = np.array([attributes(d) for d in world.dishes])
        X, y = [], []
        for week in train_weeks:
            menu = world.menus[week]
            past = world.picks[:, :week]
            f = self.features(past, menu)
            X.append(f.reshape(-1, len(FEATURES)))
            y.append((menu[None, :, None] == world.picks[:, week][:, None, :]).any(2).ravel())
        self.model = LogisticRegression(max_iter=300, C=1.0).fit(np.vstack(X), np.concatenate(y))

    def features(self, past: np.ndarray, menu: np.ndarray) -> np.ndarray:
        """past: subscribers x weeks x picks. Returns subscribers x menu x features."""
        n = past.shape[0]
        flat = past.reshape(n, -1)
        profile = self.attrs[flat].mean(1) if flat.shape[1] else np.zeros((n, self.attrs.shape[1]))
        m = self.attrs[menu]
        cuisine = profile[:, :_NC] @ m[:, :_NC].T
        protein = profile[:, _NC:_NC + _NP] @ m[:, _NC:_NC + _NP].T
        tags = profile[:, _NC + _NP:_NC + _NP + _NT] @ m[:, _NC + _NP:_NC + _NP + _NT].T
        spice = 1 - np.abs(profile[:, -1:] - m[:, -1][None, :])
        repeat = (flat[:, None, :] == menu[None, :, None]).any(2) if flat.shape[1] else np.zeros((n, len(menu)))
        counts = np.bincount(self.world.picks[:, :6].ravel(), minlength=len(self.world.dishes)) / (self.world.picks.shape[0] * 6)
        pop = np.broadcast_to(counts[menu] * 10, (n, len(menu)))
        return np.stack([cuisine, protein, tags, spice, repeat.astype(float), pop], axis=2)

    def score(self, past: np.ndarray, menu: np.ndarray) -> np.ndarray:
        f = self.features(past, menu)
        return f @ self.model.coef_[0] + self.model.intercept_[0]

    def popularity(self, past: np.ndarray, menu: np.ndarray) -> np.ndarray:
        return self.features(past, menu)[:, :, -1]

    def explain(self, past: np.ndarray, menu: np.ndarray, idx: int) -> str:
        f = self.features(past, menu)[0]
        contrib = (f[idx] - f.mean(0)) * self.model.coef_[0]
        best = int(np.argmax(contrib))
        dish = self.world.dishes[menu[idx]]
        return REASONS[best].format(cuisine=dish["cuisine"], protein=dish["protein"]) if contrib[best] > 0 else "something new to try"


def diversify(order: list[int], menu: np.ndarray, world: World, per_cuisine: int) -> list[int]:
    """Cap dishes per cuisine at the top of the menu; the rest follow in score order."""
    head, tail, used = [], [], {}
    for i in order:
        c = world.dishes[menu[i]]["cuisine"]
        if used.get(c, 0) < per_cuisine:
            used[c] = used.get(c, 0) + 1
            head.append(i)
        else:
            tail.append(i)
    return head + tail


def ranking_metrics(scores: np.ndarray, menu: np.ndarray, truth: np.ndarray, k: int = 8) -> dict:
    rel = (menu[None, :, None] == truth[:, None, :]).any(2)
    top = np.argsort(-scores, axis=1, kind="stable")[:, :k]
    hits = np.take_along_axis(rel, top, 1)
    disc = 1 / np.log2(np.arange(2, k + 2))
    ideal = disc[: min(k, truth.shape[1])].sum()
    return {"ndcg": float((hits @ disc / ideal).mean()), "recall": float((hits.sum(1) / truth.shape[1]).mean())}
