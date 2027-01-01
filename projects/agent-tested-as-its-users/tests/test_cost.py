from agentcheck import cost


def test_credits_from_what_the_runs_used():
    usage = [{"answers": 1, "tools": 0, "steps": 0}, {"answers": 0, "tools": 1, "steps": 3}]
    result = cost.estimate(usage, conversations=3000)
    # (2 + 5 + 3 * 0.13) / 2 per conversation
    assert result["credits"] == 11085 and result["dollars"] == 110.85
    assert result["sum"]["answers"] == 1 and result["sum"]["steps"] == 3
