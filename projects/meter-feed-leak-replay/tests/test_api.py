import pytest
from fastapi.testclient import TestClient

from leakreplay import sample
from leakreplay.main import app

client = TestClient(app)

NEW_DEVICE = sample.SWAPPED_DEVICE
CURING = sample.CURING_WINDOW


def evaluate(**body):
    response = client.post("/api/evaluate", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def outline(alarms):
    return sorted((a["meter_id"], a["kind"], a["cause"]) for a in alarms)


def test_health():
    assert client.get("/health").status_code == 200


def test_the_feed_as_read_today_raises_six_alarms_five_of_them_not_leaks():
    result = evaluate()
    assert outline(result["production"]) == [
        ("cold-store", "burst", "spike"),
        ("cold-store", "sustained", "water"),
        ("elm-offices", "burst", "swap"),
        ("harbor-tower", "burst", "gap"),
        ("harbor-tower", "burst", "reset"),
        ("harbor-tower", "sustained", "water"),
    ]


def test_rebuild_keeps_two_and_says_one_meter_is_blind():
    result = evaluate()
    assert outline(result["rebuilt"]["alarms"]) == [
        ("cold-store", "sustained", "water"),
        ("harbor-tower", "sustained", "water"),
    ]
    assert [b["meter_id"] for b in result["rebuilt"]["blind"]] == ["elm-offices"]
    quality = result["rebuilt"]["quality"]
    assert quality == {
        "rows": quality["rows"], "rejected": 0, "duplicates": 6, "conflicts": 2, "spikes": 1,
        "out_of_order": 3, "gaps": 1, "resets": 1, "rollovers": 1,
    }


def test_registering_the_new_device_finds_the_leak_production_missed():
    result = evaluate(devices=sample.DEVICES + [NEW_DEVICE])
    elm = [a for a in result["rebuilt"]["alarms"] if a["meter_id"] == "elm-offices"]
    assert [a["at_local"] for a in elm] == ["2026-12-17T00:00:00-05:00"]
    assert result["rebuilt"]["blind"] == []
    assert not [a for a in result["production"] if a["meter_id"] == "elm-offices" and a["kind"] == "sustained"]


def test_planned_curing_holds_that_alarm():
    result = evaluate(devices=sample.DEVICES + [NEW_DEVICE], planned=[CURING])
    assert outline(result["rebuilt"]["alarms"]) == [
        ("cold-store", "sustained", "water"),
        ("elm-offices", "sustained", "water"),
    ]
    assert [h["label"] for h in result["rebuilt"]["held_by_plan"]] == ["Slab curing"]


# minutes, leaks caught, false closures, litres lost before closing: 45 min x (18 + 90) L/min = 4860 and so on
@pytest.mark.parametrize(
    "minutes,caught,false,litres",
    [(15, 2, 1, 1620), (30, 2, 1, 3240), (45, 2, 0, 4860), (60, 2, 0, 6480), (90, 2, 0, 9720), (120, 1, 0, 10260)],
)
def test_sweep_matches_the_hand_count(minutes, caught, false, litres):
    body = {"devices": sample.DEVICES + [NEW_DEVICE], "planned": [CURING]}
    result = client.post("/api/sweep", json=body).json()
    row = next(r for r in result["rows"] if r["minutes"] == minutes)
    assert (row["caught"], row["false_closures"], row["litres_lost"]) == (caught, false, litres)
    assert result["recommended"] == 45


def test_sweep_counts_the_blind_meter_as_a_missed_leak():
    result = client.post("/api/sweep", json={}).json()
    assert all(r["caught"] <= 1 for r in result["rows"])
    assert "elm-offices" in result["blind"]


def test_own_readings_hold_every_serial_until_registered():
    text = "meter_id,device_serial,ts,counter\n" + "".join(
        f"pump-room,X1,2026-12-15T23:{m:02d}:00-05:00,{m * 2}\n" for m in range(0, 60, 5)
    )
    first = evaluate(readings_csv=text, devices=[])
    assert first["production"] == [] and first["rebuilt"]["blind"][0]["serial"] == "X1"
    device = {"meter_id": "pump-room", "serial": "X1", "litres_per_pulse": 10}
    second = evaluate(readings_csv=text, devices=[device], sustain_minutes=45)
    assert [a["kind"] for a in second["rebuilt"]["alarms"]] == ["sustained"]
    assert second["production"] and second["rebuilt"]["blind"] == []


def test_evidence_shows_what_happened_to_each_raw_row():
    alarm = next(a for a in evaluate()["production"] if a["cause"] == "spike")
    body = {"meter_id": alarm["meter_id"], "start": alarm["start"], "at": alarm["at"]}
    rows = client.post("/api/evidence", json=body).json()["rows"]
    assert any(r["fate"] == "dropped: single bad sample" for r in rows)


@pytest.mark.parametrize(
    "body,status",
    [
        ({"readings_csv": "nonsense"}, 422),
        ({"readings_csv": ""}, 422),
        ({"sustain_minutes": 0}, 422),
        ({"devices": [{"meter_id": "m", "serial": "A", "litres_per_pulse": -1}]}, 422),
        ({"planned": [{**CURING, "end": CURING["start"]}]}, 422),
        ({"planned": [{**CURING, "end": "2026-12-25T00:00:00-05:00"}]}, 422),
        ({"planned": [{**CURING, "start": "2026-12-18T20:00:00"}]}, 422),
        ({"meters": [{**sample.METERS[0], "timezone": "../etc/passwd"}]}, 422),
        ({"readings_csv": "x" * 2_100_000}, 422),
        ({"readings_csv": "x" * 4_000_000}, 413),
    ],
)
def test_bad_input_is_refused(body, status):
    assert client.post("/api/evaluate", json=body).status_code == status


def test_one_visitor_does_not_change_what_the_next_one_sees():
    evaluate(devices=sample.DEVICES + [NEW_DEVICE], planned=[CURING])
    assert len(evaluate()["rebuilt"]["blind"]) == 1


def test_sample_download_round_trips():
    text = client.get("/api/sample.csv").text
    assert evaluate(readings_csv=text)["production"] == evaluate()["production"]


def feed(rows):
    return "meter_id,device_serial,ts,counter\n" + "".join(rows)


def stamp(n):
    return f"2026-12-{1 + n // 288:02d}T{n % 288 // 12:02d}:{n % 12 * 5:02d}:00Z"


@pytest.mark.parametrize(
    "rows,devices,words",
    [
        ([f"m,S{n},{stamp(n)},1\n" for n in range(70)], [], "serials"),
        (["m,A,2026-01-01T00:00:00Z,1\n", "m,A,2026-06-01T00:00:00Z,2\n"], [], "62 days"),
        # a burst every third reading
        (
            [f"m,A,{stamp(n)},{(n // 3) * 200}\n" for n in range(900)],
            [{"meter_id": "m", "serial": "A", "litres_per_pulse": 10}],
            "alarms",
        ),
    ],
)
def test_feeds_that_would_swamp_the_screen_are_refused(rows, devices, words):
    response = client.post("/api/evaluate", json={"readings_csv": feed(rows), "devices": devices})
    assert response.status_code == 422 and words in response.json()["detail"]


def test_working_day_must_end_after_it_starts():
    meter = {**sample.METERS[0], "work_start": "18:00", "work_end": "07:00"}
    assert client.post("/api/evaluate", json={"meters": [meter]}).status_code == 422


def test_text_that_is_not_valid_unicode_is_refused_not_crashed():
    body = b'{"readings_csv": "meter_id,device_serial,ts,counter\\n\\ud800,A,2026-12-15T01:00:00Z,1\\n"}'
    for path, extra in (("/api/evaluate", b"}"), ("/api/evidence", b', "meter_id": "m", "start": 0, "at": 1}')):
        response = client.post(path, content=body[:-1] + extra, headers={"Content-Type": "application/json"})
        assert response.status_code == 422


def test_a_few_seconds_of_jitter_do_not_hide_a_leak_from_the_current_feed():
    rows = [f"m,A,2026-12-15T{23 if n < 12 else 0:02d}:{n % 12 * 5:02d}:{n * 7 % 5:02d}-05:00,{n * 10}\n"
            for n in range(12)]
    result = evaluate(readings_csv=feed(rows), devices=[{"meter_id": "m", "serial": "A", "litres_per_pulse": 10}],
                      sustain_minutes=30)
    assert outline(result["production"]) == outline(result["rebuilt"]["alarms"]) == [("m", "sustained", "water")]


def test_the_rule_test_uses_the_site_limits_the_visitor_set():
    # The toilet leak runs at 18 L/min, so a night limit of 25 must miss it at every duration.
    meters = [{**m, "night_lpm": 25} if m["id"] == "elm-offices" else m for m in sample.METERS]
    body = {"devices": sample.DEVICES + [NEW_DEVICE], "planned": [CURING], "meters": meters}
    rows = client.post("/api/sweep", json=body).json()["rows"]
    assert all("stuck toilet valve" in r["missed"] for r in rows)


def test_evidence_gives_conflicting_rows_one_set_of_litres_and_counts_what_it_leaves_out():
    text = feed([f"m,A,2026-12-15T01:{m:02d}:00-05:00,{c}\n" for m, c in ((0, 0), (5, 1), (5, 4), (10, 5))])
    body = {"readings_csv": text, "devices": [{"meter_id": "m", "serial": "A", "litres_per_pulse": 10}],
            "meter_id": "m", "start": 1797314400, "at": 1797315000}
    answer = client.post("/api/evidence", json=body).json()
    # 1 - 0 = 10 L, the second value for 01:05 gives none, 5 - 4 = 10 L
    assert [r["production_litres"] for r in answer["rows"]] == [None, 10, None, 10]
    assert answer["left_out"] == 0
    week = {"meter_id": "cold-store", "start": 1797314400, "at": 1797314400 + 86400}
    answer = client.post("/api/evidence", json=week).json()
    assert len(answer["rows"]) == 40 and answer["left_out"] > 200


def test_refusals_read_as_plain_sentences():
    answer = client.post("/api/evaluate", json={"planned": [{**CURING, "end": "2026-12-25T00:00:00-05:00"}]})
    assert answer.json()["detail"] == "planned use must end after it starts and last at most 12 hours"
