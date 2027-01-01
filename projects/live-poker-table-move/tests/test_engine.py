"""The small engine against PokerKit: the same actions must leave the same chips on every seat."""

import random

from tablemove import proof, servers
from tablemove.log import Log


def choose(hand, rng):
    """Any legal action, far looser than a player, so that showdowns and split pots happen often."""
    call, lowest, highest = hand.legal()
    roll = rng.random()
    if lowest is not None and roll < 0.2:
        return "raise", rng.choice((lowest, highest, min(highest, lowest + hand.pot)))
    if call:
        return ("fold", 0) if roll < 0.5 else ("call", 0)
    return "check", 0


def play(seed):
    rng = random.Random(seed)
    log = Log()
    table = servers.Table(1, log.open_table(1, "A"))
    players = rng.randint(2, 9)
    # Short and uneven stacks, so that all-ins and side pots are common.
    table.stacks = {s: rng.choice((150, 300, 900, 2500, 20000, 20000)) if s <= players else 0 for s in range(1, 10)}
    table.button = rng.randint(1, 9)
    assert servers.deal(log, table, 0.0, rng, late_entry=False)
    while table.hand is not None:
        action, amount = choose(table.hand, rng)
        servers.act(log, table, table.hand.to_act, action, amount, 1.0)
    return log


def test_500_hands_end_as_pokerkit_ends_them():
    different = [seed for seed in range(500) if not proof.Hands(play(seed).records()).check(1, 1)]
    assert different == []


def test_odd_chips_of_a_split_pot_go_to_one_winner_as_in_pokerkit():
    # Chosen because they split pots that do not divide by the number of winners.
    uneven = [seed for seed in range(500, 4000) if not proof.Hands(play(seed).records()).check(1, 1)]
    assert uneven == []
