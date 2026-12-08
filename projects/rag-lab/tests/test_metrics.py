import math

import pytest

from ragbench.metrics import context_precision, hit_at_k, ndcg_at_k, reciprocal_rank
from ragbench.text import token_f1

RANKED = ["dB", "dA", "dC"]
GOLD = {"dA", "dC"}


def test_hit_at_k_toy():
    assert hit_at_k(RANKED, GOLD, 1) == 0.0
    assert hit_at_k(RANKED, GOLD, 2) == 1.0
    assert hit_at_k(RANKED, {"zz"}, 3) == 0.0


def test_mrr_toy_is_one_half():
    assert reciprocal_rank(RANKED, GOLD) == 0.5
    assert reciprocal_rank(["dA"], GOLD) == 1.0
    assert reciprocal_rank(["x", "y", "dC"], GOLD) == pytest.approx(1 / 3)
    assert reciprocal_rank(["x"], GOLD) == 0.0


def test_ndcg_toy_hand_computed():
    dcg = 1 / math.log2(3) + 1 / math.log2(4)
    ideal = 1 / math.log2(2) + 1 / math.log2(3)
    assert dcg == pytest.approx(1.13093, abs=1e-5)
    assert ideal == pytest.approx(1.63093, abs=1e-5)
    assert ndcg_at_k(RANKED, GOLD, 10) == pytest.approx(0.69342, abs=1e-5)


def test_ndcg_perfect_and_empty():
    assert ndcg_at_k(["dA", "dC", "dB"], GOLD, 10) == pytest.approx(1.0)
    assert ndcg_at_k(["dB"], GOLD, 10) == 0.0
    assert ndcg_at_k(["dA"], set(), 10) == 0.0


def test_ndcg_respects_cutoff():
    assert ndcg_at_k(["x", "dA"], {"dA"}, 1) == 0.0


def test_context_precision():
    assert context_precision(["dA", "dB", "dA", "dC"], GOLD) == 0.75
    assert context_precision([], GOLD) == 0.0


def test_token_f1_hand_computed():
    assert token_f1("the cat sat", "the cat sat") == 1.0
    assert token_f1("a b", "c d") == 0.0
    assert token_f1("cat sat", "the cat sat down") == pytest.approx(2 * 1.0 * 0.5 / 1.5)
