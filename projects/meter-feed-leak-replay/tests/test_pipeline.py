"""Hand-worked cases. A reading every 5 minutes, 10 litres a pulse, so 1 pulse = 2 L/min."""

from leakreplay import pipeline

DEVICES = [{"meter_id": "m", "serial": "A", "litres_per_pulse": 10}]


def csv(*rows, serial="A"):
    lines = ["meter_id,device_serial,ts,counter"]
    for row in rows:
        clock, counter, *rest = row
        lines.append(f"m,{rest[0] if rest else serial},2026-12-15T{clock}:00-05:00,{counter}")
    return "\n".join(lines)


def run(text, devices=DEVICES):
    return pipeline.rebuild(pipeline.parse(text), devices)


def litres(result):
    return [(i.litres, i.kind) for i in result.intervals.get("m", [])]


def test_counter_differences_become_litres():
    assert litres(run(csv(("01:00", 100), ("01:05", 103), ("01:10", 103)))) == [(30, "ok"), (0, "ok")]


def test_gap_keeps_the_volume_but_spreads_it_over_the_gap():
    (only,) = run(csv(("01:00", 100), ("01:05", 100), ("04:05", 172))).intervals["m"][1:]
    assert (only.litres, only.kind, only.lpm) == (720, "gap", 4.0)
    (naive,) = pipeline.naive(pipeline.parse(csv(("01:00", 100), ("01:05", 100), ("04:05", 172))), DEVICES)["m"][1:]
    assert naive.lpm == 144.0


def test_reboot_is_a_reset_and_not_a_rollover():
    text = csv(("01:00", 7000), ("01:05", 7002), ("01:10", 0), ("01:15", 1))
    assert litres(run(text)) == [(20, "ok"), (0, "reset"), (10, "ok")]
    assert pipeline.naive(pipeline.parse(text), DEVICES)["m"][1].litres == (65536 - 7002) * 10


def test_rollover_near_the_top_of_the_register_counts_across():
    assert litres(run(csv(("01:00", 65534), ("01:05", 3)))) == [(50, "rollover")]


def test_single_bad_sample_is_dropped_up_or_down():
    for bad in (40000, 4):
        result = run(csv(("01:00", 100), ("01:05", bad), ("01:10", 106)))
        assert litres(result) == [(60, "ok")]
        assert result.spikes == 1


def test_resend_is_counted_once_and_disagreeing_resend_is_quarantined():
    text = csv(("01:00", 100), ("01:05", 101), ("01:05", 101), ("01:10", 102), ("01:10", 109), ("01:15", 104))
    result = run(text)
    assert (result.duplicates, result.conflicts) == (1, 2)
    assert litres(result) == [(10, "ok"), (30, "ok")]


def test_late_arrivals_are_put_back_in_time_order():
    result = run(csv(("01:00", 100), ("01:10", 104), ("01:05", 101)))
    assert result.out_of_order == 1
    assert litres(result) == [(10, "ok"), (30, "ok")]


def test_unregistered_serial_is_held_not_guessed():
    text = csv(("01:00", 100), ("01:05", 101), ("01:10", 0, "B"), ("01:15", 9, "B"))
    held = run(text)
    assert litres(held) == [(10, "ok")]
    assert [(h["meter_id"], h["serial"], h["rows"]) for h in held.held] == [("m", "B", 2)]
    registered = run(text, DEVICES + [{"meter_id": "m", "serial": "B", "litres_per_pulse": 100}])
    assert litres(registered) == [(10, "ok"), (900, "ok")]
    assert registered.held == []


def test_bad_rows_are_rejected_with_a_reason():
    bad = [
        "m,A,yesterday,5",
        "m,A,2026-12-15T01:00:00,5",
        "m,A,2026-12-15T01:00:00-05:00,-1",
        "m,A,2026-12-15T01:00:00-05:00,70000",
        "m,A,2026-12-15T01:00:00-05:00,1.5",
        ",A,2026-12-15T01:00:00-05:00,5",
        "m,A,2026-12-15T01:00:00-05:00",
        "m,A,9999-12-31T23:00:00-05:00,5",
    ]
    text = "\n".join(["meter_id,device_serial,ts,counter", *bad])
    parsed = pipeline.parse(text)
    assert parsed.rows == []
    assert [r["line"] for r in parsed.rejects] == [2, 3, 4, 5, 6, 7, 8, 9]
    assert "offset" in parsed.rejects[1]["reason"]


def test_wrong_header_is_refused():
    try:
        pipeline.parse("a,b\n1,2")
    except ValueError as error:
        assert "meter_id" in str(error)
    else:
        raise AssertionError("expected ValueError")


def test_meters_that_report_at_different_rates_are_each_judged_by_their_own():
    lines = ["meter_id,device_serial,ts,counter"]
    lines += [f"fast,F,2026-12-15T{h:02d}:{m:02d}:00-05:00,0" for h in range(6) for m in range(0, 60, 5)]
    lines += [f"slow,S,2026-12-15T{h:02d}:00:00-05:00,{h * 60}" for h in range(6)]
    parsed = pipeline.parse("\n".join(lines))
    devices = [{"meter_id": m, "serial": s, "litres_per_pulse": 10} for m, s in (("fast", "F"), ("slow", "S"))]
    # 60 pulses an hour is 600 L an hour, 10 L/min: neither a gap nor a 120 L/min spurt
    assert {(i.kind, i.lpm) for i in pipeline.rebuild(parsed, devices).intervals["slow"]} == {("ok", 10.0)}
    assert {i.lpm for i in pipeline.naive(parsed, devices)["slow"]} == {10.0}


def test_current_feed_uses_the_factor_of_the_earliest_meter_whatever_the_order_of_registration():
    text = csv(("01:00", 100), ("01:05", 101), ("01:10", 0, "B"), ("01:15", 9, "B"))
    new = {"meter_id": "m", "serial": "B", "litres_per_pulse": 100}
    parsed = pipeline.parse(text)
    assert pipeline.naive(parsed, [new, *DEVICES]) == pipeline.naive(parsed, [*DEVICES, new])
    assert pipeline.naive(parsed, [new, *DEVICES])["m"][0].litres == 10
