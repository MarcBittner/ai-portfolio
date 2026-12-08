from feedlab import evaluate, quality
from feedlab.ticks import SESSION_TICKS, session


def test_session_is_deterministic():
    a, fa = session()
    b, fb = session()
    assert a == b and fa == fb


def test_every_injected_fault_is_found_with_no_false_alarms():
    d = evaluate.score_detectors()
    assert d["total_hit"] == d["total_truth"] == 5
    assert d["false_alarms"] == 0


def test_clean_feed_has_no_findings():
    ticks, _ = session()
    clean = [t for t in ticks if t["seq"] not in (1200, 2500, 5200)]
    kinds = {f["kind"] for f in quality.detect(clean)}
    assert "crossed_quote" not in kinds and "out_of_order_time" not in kinds


def test_duplicate_does_not_shift_later_sequence_numbers():
    ticks, _ = session()
    assert max(t["seq"] for t in ticks) == SESSION_TICKS
