import itertools

import pytest

from shipgate.data_io import Row
from shipgate.engine import Settings

_ids = itertools.count()


def rows(label, family, split, pairs, text=""):
    """One row per (current_score, candidate_score) pair."""
    return [Row(f"r{next(_ids)}", split, label, family, c, n, text) for c, n in pairs]


@pytest.fixture
def make_rows():
    return rows


@pytest.fixture
def settings():
    # 1000 requests a day, half of them attacks: 500 benign, so 100 false alarms a day is a 20% rate.
    return Settings(requests_per_day=1000, attack_share_pct=50, false_alarms_per_day=100,
                    min_gain_pts=2, max_family_drop_pts=5, escalate_share_pct=100, headroom_pct=0)
