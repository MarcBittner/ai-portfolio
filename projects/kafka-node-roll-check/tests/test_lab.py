"""The forecast against a roll of real Kafka brokers, recorded by lab/measure_roll.py."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "lab"))
from compare import forecast, speeds  # noqa: E402

GATE, READY = (json.loads((ROOT / f"docs/lab-{m}.json").read_text()) for m in ("gate", "ready"))


def test_the_recorded_rolls_say_what_the_page_says():
    assert READY["write_errors"] == {"NOT_ENOUGH_REPLICAS": 2679}
    assert GATE["write_errors"] == {} and GATE["any_partition_refusing_s"] == 0
    assert GATE["gate_exit"] == 0 and GATE["budget_after"] == 1


def test_speeds_read_off_the_gated_roll_forecast_the_other_one():
    speed = speeds(GATE)
    assert forecast(GATE, speed).topics["events"].refused_s == 0
    r = forecast(READY, speed)
    # 9.8 s forecast, 14.2 s measured: the right answer to go or hold, not a stopwatch.
    assert r.topics["events"].refused_s == pytest.approx(9.8, abs=0.1)
    assert READY["any_partition_refusing_s"] == 14.2
