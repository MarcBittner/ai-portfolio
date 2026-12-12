from lreb import clips, fanout
from lreb.ratelimit import TokenBuckets


def test_bucket_allows_burst_then_limits_then_refills():
    t = [0.0]
    b = TokenBuckets(capacity=3, refill_per_s=2, clock=lambda: t[0])
    assert [b.allow(("r", "u"))[0] for _ in range(4)] == [True, True, True, False]
    ok, retry = b.allow(("r", "u"))
    assert not ok and 0 < retry <= 0.5
    t[0] = 1.0
    assert b.allow(("r", "u"))[0]
    assert b.allow(("r", "other"))[0]


def test_fanout_coalescing_reduces_messages():
    r = fanout.simulate(50_000, 80)
    assert r["coalesced_messages"] < r["naive_messages"] / 10
    assert r["api_to_shard_messages"] == r["active_windows"] * 100
    assert fanout.simulate(50_000, 80) == r


def test_clip_suggest_finds_peaks_and_skips_overlap():
    hist = [(b, 10) for b in range(180)]
    hist[25] = (25, 200)
    hist[26] = (26, 150)
    hist[75] = (75, 220)
    out = clips.suggest(hist, 10)
    assert [c["peak_s"] for c in out] == [250, 750]
    assert out[0]["start_s"] == 240 and out[0]["end_s"] == 270


def test_clip_suggest_quiet_room_has_none():
    assert clips.suggest([(b, 10) for b in range(60)], 10) == []
    assert clips.suggest([], 10) == []
