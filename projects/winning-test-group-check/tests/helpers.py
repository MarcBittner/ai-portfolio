import numpy as np

from groupcheck.shape import CELLS, members
from groupcheck.synth import cell_rates, cell_shares


def exact_counts(users=400_000, gain=0.07, effects=()):
    """Counts with no chance in them: every cell gets exactly its expected users and trials."""
    people = cell_shares() * users / 2
    effect = np.full(len(CELLS), float(gain))
    for group, value in effects:
        effect[members(group)] = value
    rates = cell_rates()
    return np.rint(
        np.column_stack([people, people * rates, people, people * rates * (1 + effect)])
    ).astype(int)


def by_key(result):
    return {tuple(g["key"]): g for g in result["groups"]}
