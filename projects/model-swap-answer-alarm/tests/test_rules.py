"""The hard rule: which kind got worse, said from a handful of scores."""

import json
from pathlib import Path

import pytest

from swapalarm import detector, replay
from world import special_day

EXPECTED = json.loads((Path(__file__).parent / "expected_days.json").read_text())


def watch(name, per_20=2):
    """Runs the alarm on a made day of part (c), scored at per_20 in 20."""
    rows = special_day(name)
    scored, missing = [], 0
    for r in rows:
        if replay.draw(r["i"]) < per_20:
            if r["timeout"]:
                missing += 1
            else:
                scored.append((r["t"], r["kind"], r[f"scored_wrong_{r['live']}"]))
    from world import checks

    stricter = 11 if name == "scorer" else None
    moved = [(t, sum(m)) for t, m in checks(f"special-{name}", stricter)]
    return detector.watch(scored, replay.usual_shares(), replay.limit_for(per_20), moved), scored, missing


def share_wrong(scored, after):
    part = [w for t, _, w in scored if (t >= 8 * 3600) == after]
    return sum(part) / len(part)


@pytest.mark.parametrize("name", list(EXPECTED))
def test_days_that_look_like_a_worse_model(name):
    seen, scored, missing = watch(name, 5)
    want = EXPECTED[name]
    assert sorted(seen.alarms) == want["alarms"]
    assert (seen.scorer_changed_at is not None) == want["scorer_changed"]
    if want.get("overall_average_falls"):
        assert share_wrong(scored, True) > share_wrong(scored, False)
    if want.get("missing_scores_counted"):
        assert missing > 100 and len(scored) + missing == sum(replay.draw(i) < 5 for i in range(24 * 300))
