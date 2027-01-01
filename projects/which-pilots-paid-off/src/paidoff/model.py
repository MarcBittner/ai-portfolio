"""From effects to money, and the correction for having picked the best-looking ones."""

from dataclasses import dataclass

import numpy as np

DRAWS = 4000
TOP = 3
STOP_BELOW = 0.1  # this tool's own choice, fixed before any run


@dataclass
class Money:
    value: np.ndarray  # dollars a year after running cost
    gross: np.ndarray
    hours: np.ndarray | None  # hours a year saved, money or not


def money(improvement, volume, worth, cost, through, changed_share, named_hours, hours_per_unit) -> Money:
    """`through` is "measure" when the measure records what happened, "changed" when it only grades
    the suggestion, so that money follows the share of plans the suggestion actually changed."""
    improvement = np.asarray(improvement, dtype=float)
    hours = None
    if hours_per_unit is not None:
        hours = improvement * volume * hours_per_unit
        gross = np.clip(hours, 0, named_hours) * worth
    else:
        gross = improvement * volume * worth
    share = changed_share if through == "changed" else float(changed_share > 0)
    gross = gross * share
    return Money(value=gross - cost, gross=gross, hours=hours)


def correct(effects: np.ndarray, ses: np.ndarray, seed: int, draws: int = DRAWS) -> np.ndarray:
    """Draws of the true effects under one normal model: theta ~ N(mu, tau), seen with error.

    The spread tau between ideas is weighed over a grid, so that an unsure spread stays unsure.
    Returns an array of draws by ideas, in the unit of `effects`.
    """
    y, se = np.asarray(effects, float), np.maximum(np.asarray(ses, float), 1e-6)
    grid = np.linspace(0.01, 3 * (y.std() + se.mean()), 400)
    var = se**2 + grid[:, None] ** 2
    v_mu = 1 / (1 / var).sum(axis=1)
    mu_hat = (y / var).sum(axis=1) * v_mu
    log_p = 0.5 * np.log(v_mu) - 0.5 * (np.log(var) + (y - mu_hat[:, None]) ** 2 / var).sum(axis=1)
    p = np.exp(log_p - log_p.max())

    rng = np.random.default_rng(seed)
    pick = rng.choice(len(grid), size=draws, p=p / p.sum())
    mu = rng.normal(mu_hat[pick], np.sqrt(v_mu[pick]))
    tau2 = grid[pick] ** 2
    post_var = 1 / (1 / se**2 + 1 / tau2[:, None])
    post_mean = post_var * (y / se**2 + (mu / tau2)[:, None])
    return rng.normal(post_mean, np.sqrt(post_var))


def top_share(values: np.ndarray) -> np.ndarray:
    """For each idea, the share of draws in which it is among the best three."""
    third = -np.sort(-values, axis=1)[:, TOP - 1 : TOP]
    return ((values >= third) & (values > 0)).mean(axis=0)
