"""Tries every repair for real on one batch and scores it on labels no repair has seen."""
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import rules
from .rules import LEARNERS, Score

Answers = Callable[[np.ndarray], np.ndarray]


def chip_features(x: np.ndarray) -> np.ndarray:
    """Brightness and edge strength in an 8 x 8 grid: a small fixed eye, so that only the last layer is trained."""
    return np.concatenate([_grid(x[i:i + 250]) for i in range(0, len(x), 250)])


def _grid(x: np.ndarray) -> np.ndarray:
    n = len(x)
    dx = np.pad(np.abs(x[:, :, 1:] - x[:, :, :-1]), ((0, 0), (0, 0), (0, 1)))
    dy = np.pad(np.abs(x[:, 1:] - x[:, :-1]), ((0, 0), (0, 1), (0, 0)))
    ridge = np.pad(np.abs(2 * x[:, 2:-2] - x[:, :-4] - x[:, 4:]), ((0, 0), (2, 2), (0, 0)))
    return np.hstack([m.reshape(n, 8, 3, 8, 3).mean((2, 4)).reshape(n, -1) for m in (x, dx, dy, ridge)])


@dataclass
class Base:
    """The approved model, what it was trained on, and home data it never saw."""

    x: np.ndarray
    y: np.ndarray
    held_x: np.ndarray
    held_y: np.ndarray
    names: list[str]
    features: Callable[[np.ndarray], np.ndarray]
    level: Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]]  # offset and spread used to undo gain and offset

    @staticmethod
    def fit(features, y, weight=None):
        model = make_pipeline(StandardScaler(), LogisticRegression(C=0.05, max_iter=500))
        return model.fit(features, y, logisticregression__sample_weight=weight)

    @cached_property
    def home_features(self) -> np.ndarray:
        return self.features(self.x)

    @cached_property
    def model(self):
        return self.fit(self.home_features, self.y)

    @cached_property
    def trained_mix(self) -> np.ndarray:
        return np.array([(self.y == c).mean() for c in self.model.classes_])

    @cached_property
    def home_level(self):
        return self.level(self.x)

    def correct_feed(self, x: np.ndarray) -> np.ndarray:
        """Gain and offset are measured on the batch itself, so a healthy batch comes back unchanged."""
        (home_mid, home_spread), (mid, spread) = self.home_level, self.level(x)
        return (x - mid) / np.maximum(spread, 1e-9) * home_spread + home_mid

    def probabilities(self, x: np.ndarray) -> np.ndarray:
        return self.model.predict_proba(self.features(x))

    def answers(self, x: np.ndarray, feed=False, mix=False) -> np.ndarray:
        p = self.probabilities(self.correct_feed(x) if feed else x)
        if mix:
            p = rules.reweight(p, self.trained_mix)[1]
        return self.model.classes_[p.argmax(1)]

    def learn(self, repair: str, x: np.ndarray, y: np.ndarray) -> Answers:
        if repair == "tune":
            model = self.fit(self.features(x), y)
        else:
            # The field labels together weigh as much as the home data, however few they are.
            weight = np.r_[np.ones(len(self.y)), np.full(len(y), len(self.y) / len(y))]
            model = self.fit(np.concatenate([self.home_features, self.features(x)]), np.r_[self.y, y], weight)
        return lambda batch: model.predict(self.features(batch))


def water_level(x: np.ndarray):
    """Vessels lie along the rows, so the top and bottom three rows are open water whatever the class.
    A border that hulls can reach would mistake a new class mix for a new camera gain."""
    water = np.concatenate([x[:, :3], x[:, -3:]], axis=1)
    return water.mean(), water.std()


def column_level(x: np.ndarray):
    return x.mean(0), np.where(x.std(0) < 1e-9, 1.0, x.std(0))


def build(base: Base, repair: str, teach_x: np.ndarray, teach_y: np.ndarray) -> tuple[Answers | None, str]:
    """The repaired model as a function of a whole batch, or the reason it cannot be made."""
    if repair in LEARNERS:
        if len(teach_y) == 0:
            return None, "No teaching labels yet."
        if repair == "tune" and len(set(teach_y.tolist())) < 2:
            return None, "The teaching labels hold only one class."
        return base.learn(repair, teach_x, teach_y), ""
    return (lambda x: base.answers(x, feed=repair in ("feed", "both"), mix=repair in ("mix", "both"))), ""


def by_class(said: np.ndarray, truth: np.ndarray, names: list[str]) -> dict[str, tuple[int, int]]:
    return {names[c]: (int((said[truth == c] == c).sum()), int((truth == c).sum())) for c in np.unique(truth)}


def attempt(base: Base, repair: str, batch: np.ndarray, truth: np.ndarray, proof: np.ndarray,
            teach: np.ndarray) -> tuple[Score, np.ndarray | None]:
    """Make the repair and score it. truth is read only at the proof and teach positions."""
    run, problem = build(base, repair, batch[teach], truth[teach])
    if run is None:
        return Score(repair, 0, len(proof), impossible=problem), None
    said = run(batch)
    right = int((said[proof] == truth[proof]).sum())
    home_now = (run(base.held_x) == base.held_y).mean()
    home_before = (base.answers(base.held_x) == base.held_y).mean()
    rising = False
    if repair in LEARNERS and len(teach) >= 20 and len(proof):
        half, _ = build(base, repair, batch[teach[: len(teach) // 2]], truth[teach[: len(teach) // 2]])
        rising = half is not None and right - int((half(batch)[proof] == truth[proof]).sum()) >= 0.05 * len(proof)
    return Score(repair, right, len(proof), float(home_before - home_now),
                 by_class(said[proof], truth[proof], base.names), rising), said
