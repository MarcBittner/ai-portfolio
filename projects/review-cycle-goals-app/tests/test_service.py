from reviewcycle.service import weighted_progress


def test_weighted_progress_uses_weights():
    goals = [{"weight": 75, "progress": 100}, {"weight": 25, "progress": 0}]
    assert weighted_progress(goals) == 75


def test_weighted_progress_empty_is_zero():
    assert weighted_progress([]) == 0
