from stormdesk import scenario as sc

KNOWN = {g[0] for g in sc.GAUGES}


def test_accepts_a_normal_reading():
    assert sc.check_reading("SBL1", 9.0, 5, 5, KNOWN, 8.0) is None


def test_rejects_bad_readings():
    assert "unknown" in sc.check_reading("SBL9", 9.0, 5, 5, KNOWN, None)
    assert "stale" in sc.check_reading("SBL1", 9.0, 4, 5, KNOWN, 8.0)
    assert "outside" in sc.check_reading("SBL1", 99.9, 5, 5, KNOWN, 8.0)
    assert "jump" in sc.check_reading("SBL1", 20.0, 5, 5, KNOWN, 8.0)


def test_scripted_feed_covers_every_step():
    for series in [*sc.STAGES.values(), *sc.RAIN.values(), sc.CELLS]:
        assert len(series) == sc.LAST_STEP + 1
    assert sc.clock(sc.HISTORY_STEPS) == "14:00"
