"""Why a clock that slips breaks the picture, and what the forecast may know."""

from clocktimer import forecast, sim, timecode

EVENING = sim.Evening.prepared()


def test_hand_calculation_room_for_a_slow_and_a_fast_clock():
    assert EVENING.room_ms(slow=True) == 19.0   # 20 waiting - 1 network
    assert EVENING.room_ms(slow=False) == 21.0  # 40 store - 19


def test_at_twelve_millionths_a_slow_clock_has_about_26_minutes():
    steady = sim.Evening.prepared(rate_ppm=12.0, rise=0.0, jitter_ms=0.0)
    late = steady.first_late(steady.loss, steady.loss + 3600)
    assert abs((late - steady.loss) / 60 - 26.4) < 0.1


def test_a_fast_clock_fails_when_the_store_is_full():
    fast = sim.Evening.prepared(rate_ppm=-12.0, rise=0.0, jitter_ms=0.0)
    late = fast.first_late(fast.loss, fast.loss + 3600)
    assert abs((late - fast.loss) - 21.0 / 0.012) < 1


def test_the_error_is_read_at_the_receiver():
    t = EVENING.now
    assert abs(EVENING.reading(t) - EVENING.error_ms(t - 5)) < 0.05


def test_later_readings_do_not_change_the_forecast():
    known = EVENING.readings(EVENING.now)
    before = forecast.forecast(known, EVENING.now)
    after = forecast.forecast(known + [(EVENING.now + 60, 500.0), (EVENING.now + 120, -9.0)], EVENING.now)
    assert before == after


def test_the_truth_lies_inside_the_band_and_the_early_edge_is_early():
    f = forecast.forecast(EVENING.readings(EVENING.now), EVENING.now)
    for t in range(int(EVENING.now), int(EVENING.half_time), 60):
        low, high = f.band(t)
        assert low <= EVENING.error_ms(t) <= high
    truth = EVENING.first_late(EVENING.loss, EVENING.half_time + 600)
    assert f.early_edge(19.0 - EVENING.jitter_ms) <= truth <= f.late_edge(19.0)


def test_time_code_skips_two_numbers_at_a_full_minute_but_not_the_tenth():
    def first_of_minute(minute):
        n = next(i for i in range(0, 80000, 2) if timecode.from_index(i).mm == minute)
        return timecode.from_index(n)

    assert first_of_minute(1).ff == 2
    assert first_of_minute(10).ff == 0


def test_two_pictures_share_a_number_and_a_mark_tells_them_apart():
    a, b = timecode.from_index(1000), timecode.from_index(1001)
    assert (a.hh, a.mm, a.ss, a.ff) == (b.hh, b.mm, b.ss, b.ff)
    assert (a.pair, b.pair) == (0, 1)


def test_time_codes_are_unique_and_survive_the_side_data():
    seen = set()
    for i in range(70000, 110000):
        code = timecode.from_index(i)
        assert timecode.unpack(code.pack()) == code
        seen.add(code)
    assert len(seen) == 40000
