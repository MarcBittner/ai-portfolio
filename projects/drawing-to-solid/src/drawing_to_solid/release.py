"""Release gate and model registry: a model serves customers only after it passes held-out drawings."""

from functools import cache

import numpy as np

from . import detector
from .drawings import Hole, random_drawing

VERSIONS = {
    "v1": "Trained on clean CAD exports only",
    "v2": "Trained on clean exports and simulated paper scans",
}
SLICES = {"Clean CAD exports": False, "Scanned paper prints": True}
GATE = {"recall": 0.97, "precision": 0.97, "diameter_error_px": 1.0}
DRAWINGS_PER_SLICE = 25


def read_holes(version: str, image: np.ndarray) -> list[tuple[Hole, float]]:
    weights = detector.load(version)
    kept: list[tuple[Hole, float]] = []
    for raw, p in detector.detect(weights, image):
        h = detector.refine_radius(image, raw)
        same = any((h.x - k.x) ** 2 + (h.y - k.y) ** 2 < max(k.r, 7) ** 2 for k, _ in kept)
        if not same and detector.ring_support(image, h) >= 0.7:
            kept.append((h, p))
    return kept


def score(truth: list[Hole], found: list[Hole]) -> tuple[int, list[float]]:
    left = list(found)
    errors = []
    for t in truth:
        near = [f for f in left if (f.x - t.x) ** 2 + (f.y - t.y) ** 2 <= 16]
        if near:
            best = min(near, key=lambda f: (f.x - t.x) ** 2 + (f.y - t.y) ** 2)
            left.remove(best)
            errors.append(abs(best.r - t.r) * 2)
    return len(errors), errors


@cache
def evaluate(version: str) -> dict:
    rows = []
    for name, scanned in SLICES.items():
        rng = np.random.default_rng(9000 + scanned)
        truth_n = found_n = matched_n = exact = 0
        errors: list[float] = []
        for _ in range(DRAWINGS_PER_SLICE):
            d = random_drawing(rng, scanned=scanned)
            found = [h for h, _ in read_holes(version, d.image)]
            matched, err = score(d.holes, found)
            truth_n += len(d.holes)
            found_n += len(found)
            matched_n += matched
            errors += err
            exact += matched == len(d.holes) == len(found)
        row = {
            "slice": name,
            "drawings": DRAWINGS_PER_SLICE,
            "holes": truth_n,
            "recall": matched_n / truth_n,
            "precision": matched_n / found_n if found_n else 0.0,
            "diameter_error_px": float(np.mean(errors)) if errors else 99.0,
            "fully_correct": exact,
        }
        row["passed"] = (
            row["recall"] >= GATE["recall"]
            and row["precision"] >= GATE["precision"]
            and row["diameter_error_px"] <= GATE["diameter_error_px"]
        )
        rows.append(row)
    return {"version": version, "gate": GATE, "slices": rows, "passed": all(r["passed"] for r in rows)}


class Registry:
    def __init__(self):
        self.reset()

    def reset(self):
        self.history = ["v1"]
        self.checked: set[str] = set()

    @property
    def active(self) -> str:
        return self.history[-1]

    def check(self, version: str) -> dict:
        report = evaluate(version)
        self.checked.add(version)
        return report

    def promote(self, version: str) -> None:
        if version not in self.checked:
            raise ValueError("Run the release check on this version first.")
        if not evaluate(version)["passed"]:
            raise ValueError("This version failed the release check and cannot be promoted.")
        if version == self.active:
            raise ValueError("This version is already serving.")
        self.history.append(version)

    def rollback(self) -> None:
        if len(self.history) == 1:
            raise ValueError("There is no earlier version to roll back to.")
        self.history.pop()

    def state(self) -> dict:
        return {
            "active": self.active,
            "versions": [{"id": k, "note": v, "checked": k in self.checked} for k, v in VERSIONS.items()],
            "can_rollback": len(self.history) > 1,
        }
