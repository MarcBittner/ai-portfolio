from auction_ops import venue
from auction_ops.scenarios import BY_ID


def test_seed_log_has_500_cycles_and_three_missed_cutoffs():
    log = venue.seed_log()
    assert len(log) == 500
    assert [c["n"] for c in log if c["missed"]] == [142, 288, 434]
    assert all(c["cutoff_margin_ms"] < 0 for c in log if c["missed"])
    assert all(c["matched"] + c["unmatched"] == c["orders"] for c in log)


def test_seed_log_is_deterministic():
    assert venue.seed_log() == venue.seed_log()


def test_board_starts_healthy_mid_session_with_two_missed_cutoffs():
    s = venue.Board().summary()
    assert (s["cycles"], s["missed_cutoffs"], s["state"], s["node"]) == (420, 2, "HEALTHY", venue.ONPREM)
    assert len(s["recent"]) == 15


def test_ticking_reaches_the_third_seeded_miss():
    b = venue.Board()
    for _ in range(14):
        b.tick()
    assert b.summary()["missed_cutoffs"] == 3


def test_outage_makes_every_auction_miss_until_quiesced():
    b = venue.Board()
    b.apply_incident(BY_ID["site-outage"])
    assert b.summary()["state"] == "DOWN"
    before = b.summary()["missed_cutoffs"]
    for _ in range(3):
        b.tick()
    assert b.summary()["missed_cutoffs"] == before + 3
    b.paused = True
    assert b.tick() is None
    assert b.summary()["state"] == "DOWN"


def test_replica_lag_incident_degrades_health():
    b = venue.Board()
    b.apply_incident(BY_ID["replica-lag-40s"])
    assert b.summary()["replica_lag_s"] == 40
    assert b.lag_s > venue.RPO_LIMIT_S
