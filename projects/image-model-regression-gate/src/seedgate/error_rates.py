"""How often would this gate be wrong? Replay it on losses whose true size is known."""

import numpy as np

from .rules import ROUNDS, bounds

RUNS = 3000


def replay(losses, allowed_loss, cells, true_losses, runs=RUNS):
    """Draw from the real spread of one pair, shifted to each true loss, and judge every draw."""
    centred = np.asarray(losses, float) - np.mean(losses)
    draws = np.random.default_rng(5).choice(centred, (runs, ROUNDS[-1]))
    out = []
    for true in true_losses:
        state = np.zeros(runs, int)  # 0 open, 1 pass, 2 block
        seeds = np.full(runs, ROUNDS[-1])
        for n in ROUNDS:
            _, low, high = bounds(draws[:, :n] + true, cells)
            now = np.where(low > allowed_loss, 2, np.where(high <= allowed_loss, 1, 0))
            seeds[(state == 0) & (now > 0)] = n
            state = np.where(state == 0, now, state)
        out.append(
            {
                "true_loss": float(true),
                "pass": float((state == 1).mean()),
                "block": float((state == 2).mean()),
                "person": float((state == 0).mean()),
                "seeds": float(seeds.mean()),
            }
        )
    return out
