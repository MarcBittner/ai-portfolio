"""The gate: what a handful of field labels can prove, and which repair may go out."""
from dataclasses import dataclass, field

import numpy as np
from scipy.stats import beta

# Least disruptive first. The order is the tie-break: a config change beats a new model version.
REPAIRS = {
    "leave": {"name": "Leave it running", "cost": "Nothing changes",
              "what": "The model as it is, on the batch as it came."},
    "feed": {"name": "Correct the feed", "cost": "Config change in front of the model",
             "what": "Measure the camera's gain and offset from the open water in each picture and undo them. No labels used."},
    "mix": {"name": "Re-weight the class mix", "cost": "Config change behind the model",
            "what": "Estimate how common each class is this week from the model's own answers and adjust. No labels used."},
    "both": {"name": "Correct the feed and re-weight", "cost": "Two config changes",
             "what": "The two corrections above, one after the other."},
    "retrain": {"name": "Retrain with home data", "cost": "New model version, full approval again",
                "what": "Fit again on the original training data plus the teaching labels from this site."},
    "tune": {"name": "Fine-tune on field labels only", "cost": "New model version, full approval again",
             "what": "Fit again on this site's teaching labels alone. Quick, and it forgets the rest."},
}
LEARNERS = ("retrain", "tune")
# What it means when this is the smallest change that passes.
POINTS_TO = {
    "leave": "Whatever the drift alarm says, the model still does its job here.",
    "feed": "This points to the feed: the input changed, not what it shows.",
    "mix": "This points to the traffic: the class mix changed, not how things look.",
    "both": "This points to two causes at once: the input and the class mix.",
    "retrain": "No smaller change is proven to be enough. This points to things the model has not learned.",
    "tune": "No smaller change is proven to be enough. This points to things the model has not learned.",
}
FAMILY_ALPHA = 0.05
CLASS_FLOOR = 0.5
CLASS_ALPHA = 0.01


@dataclass
class Score:
    repair: str
    right: int
    n: int
    home_loss: float = 0.0
    classes: dict[str, tuple[int, int]] = field(default_factory=dict)
    rising: bool = False
    impossible: str = ""


@dataclass
class Judged:
    repair: str
    status: str
    why: str
    low: float
    high: float
    score: Score


@dataclass
class Decision:
    action: str  # ship, label or pull
    repair: str | None
    title: str
    why: str


def bounds(right: int, n: int, alpha: float) -> tuple[float, float]:
    """Exact binomial bounds, alpha on each side."""
    if n == 0:
        return 0.0, 1.0
    low = 0.0 if right == 0 else float(beta.ppf(alpha, right, n - right + 1))
    high = 1.0 if right == n else float(beta.ppf(1 - alpha, right + 1, n - right))
    return low, high


def labels_needed(rate: float, floor: float, alpha: float, most: int) -> int | None:
    """Smallest sample that would prove the floor if the share right stays as it is."""
    for n in range(1, most + 1):
        if bounds(int(rate * n + 1e-9), n, alpha)[0] >= floor:
            return n
    return None


def reweight(p: np.ndarray, trained_mix: np.ndarray, steps: int = 300) -> tuple[np.ndarray, np.ndarray]:
    """Class mix of an unlabelled batch by expectation maximisation, and the answers adjusted to it."""
    mix = trained_mix.astype(float)
    new = p
    for _ in range(steps):
        new = p * (mix / trained_mix)
        new = new / np.maximum(new.sum(1, keepdims=True), 1e-12)
        step = new.mean(0)
        done = np.abs(step - mix).max() < 1e-7
        mix = step
        if done:
            break
    return mix, new


def psi_shares(before, now) -> float:
    a, b = (np.maximum(np.asarray(v, float), 1e-3) for v in (before, now))
    return float(((b - a) * np.log(b / a)).sum())


def psi(before: np.ndarray, now: np.ndarray) -> float:
    """Population stability index over tenths of the training data."""
    edges = np.unique(np.quantile(before, np.linspace(0, 1, 11)[1:-1]))
    shares = [np.bincount(np.searchsorted(edges, v, side="right"), minlength=len(edges) + 1) / len(v)
              for v in (before, now)]
    return psi_shares(*shares)


def points(x: float) -> str:
    # The nudge rounds exact halves up, as the browser does, so that both show the same figure.
    return f"{100 * x + 1e-9:.1f}"


def pct(x: float) -> str:
    return points(x) + "%"


def judge(s: Score, floor: float, home_tol: float, alpha: float) -> Judged:
    low, high = bounds(s.right, s.n, alpha)

    def out(status, why):
        return Judged(s.repair, status, why, low, high, s)

    if s.impossible:
        return out("impossible", s.impossible)
    if s.n == 0:
        return out("unproven", "No proof labels yet.")
    if high < floor:
        return out("fail", f"At best {pct(high)} right. The floor is {pct(floor)}.")
    if s.home_loss > home_tol + 1e-9:
        return out("blocked", f"Loses {points(s.home_loss)} points on home data. At most {points(home_tol)} is allowed.")
    for name, (right, n) in s.classes.items():
        if n and bounds(right, n, CLASS_ALPHA)[1] < CLASS_FLOOR:
            return out("blocked", f"The total hides a lost class: only {right} of {n} {name} found.")
    if low >= floor:
        return out("pass", f"At least {pct(low)} right. The floor is {pct(floor)}.")
    return out("unproven", f"Somewhere from {pct(low)} to {pct(high)}. The floor of {pct(floor)} lies inside.")


def _could_still_pass(j: Judged, floor: float, home_tol_ok: bool, alpha: float, final_n: int) -> bool:
    if j.repair in LEARNERS:
        return home_tol_ok and (j.status == "unproven" or (j.status == "fail" and j.score.rising))
    if j.status != "unproven":
        return False
    rate = j.score.right / j.score.n if j.score.n else 1.0
    return bounds(int(rate * final_n + 1e-9), final_n, alpha)[0] >= floor


def decide(judged: list[Judged], floor: float, alpha: float, rounds: int, max_rounds: int, per_round: int,
           home_tol: float = 0.02) -> Decision:
    order = list(REPAIRS)
    judged = sorted(judged, key=lambda j: order.index(j.repair))
    for j in judged:
        if j.status == "pass":
            skipped = [REPAIRS[o.repair]["name"].lower() for o in judged if o.status == "pass" and o is not j]
            extra = f" Also passes, but changes more: {', '.join(skipped)}." if skipped else ""
            return Decision("ship", j.repair, REPAIRS[j.repair]["name"], f"{j.why} {POINTS_TO[j.repair]}{extra}")
    open_ones = [j for j in judged if _could_still_pass(
        j, floor, j.score.home_loss <= home_tol + 1e-9, alpha, max_rounds * per_round)]
    if rounds < max_rounds and open_ones:
        names = ", ".join(REPAIRS[j.repair]["name"].lower() for j in open_ones)
        return Decision("label", None, "Read another round of labels",
                        f"Nothing is proven yet. Still in the running: {names}.")
    why = "The label plan is used up and no version is proven to reach the floor." if rounds >= max_rounds else \
        "No version is proven to reach the floor, and at today's rates the rest of this label plan would not prove one."
    return Decision("pull", None, "Take the model off this feed",
                    f"{why} People read this feed for now.")


def watch(right: int, n: int, floor: float) -> str:
    """Next batch, one look at 5%: is what we shipped still above the floor?"""
    low, high = bounds(right, n, FAMILY_ALPHA)
    return "held" if low >= floor else "broken" if high < floor else "unclear"
