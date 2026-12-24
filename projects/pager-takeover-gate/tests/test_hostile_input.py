"""Input that once ended in a server error, or in a container killed for its memory."""
import time

import pytest
from fastapi.testclient import TestClient
from helpers import dataset, flat, incident, monitor_tf

from pagergate import main
from pagergate.replay import replay_service
from pagergate.suggest import Gateway
from pagergate.terraform import read

client = TestClient(main.app, raise_server_exceptions=False)
PACK = client.get("/api/example").json()


def ask(path="/api/replay", terraform=PACK["terraform"], metrics=PACK["metrics"], incidents=PACK["incidents"]):
    service = {"name": "lab-results", "tier": 1, "hours": 5, "terraform": terraform}
    own = {"metrics": metrics, "incidents": incidents}
    if path == "/api/chart":
        return client.post(path, json={"service": service, "own": own, "incident": "INC-1", "monitor": "results_late"})
    roster = {"sre": 4, "borrowed": 0, "hours": 24, "nights_per_month": 1}
    return client.post(path, json={"services": [service], "own": own, "roster": roster})


def test_a_number_too_large_to_store_is_refused_with_its_line():
    r = ask(metrics=PACK["metrics"].replace(",60,", ",1e300,", 1))
    assert r.status_code == 422 and "line 2" in r.json()["detail"]


@pytest.mark.parametrize("old, new, says", [
    ("400", "1e999", "must be a number"),
    ("> 400", "> 1e999", "too large"),
    ("} > 400", "} * 1e200 * 1e200 > 400", "too large"),
    ("critical = 400", 'critical = "nan"', "must be a number"),
    ("  tags", '  evaluation_delay = "1e999"\n  tags', "must be a number"),
    ("  tags", '  notify_no_data = true\n  no_data_timeframe = "nan"\n  tags', "must be a number"),
    ("monitor_thresholds {", "monitor_thresholds = {", "must be a block"),
    ("monitor_thresholds {\n    critical = 400\n  }", "monitor_thresholds = 5", "must be a block"),
])
def test_an_odd_monitor_blocks_the_takeover_and_says_why(old, new, says):
    text = PACK["terraform"].replace(old, new)
    r = ask(terraform=text)
    assert r.status_code == 200, r.text
    s = r.json()["services"][0]
    assert not s["ready"] and any(says in b["text"] for b in s["blockers"]), s["blockers"]
    assert ask("/api/chart", terraform=text).status_code == 422


def test_a_file_of_the_wrong_shape_is_not_valid_terraform():
    r = ask(terraform="locals = 3")
    assert r.status_code == 200 and "not valid Terraform" in r.json()["services"][0]["blockers"][0]["text"]


def test_few_rows_spread_over_many_minutes_are_refused_before_they_fill_the_memory():
    rows = [f"{t},x,service:lab-results|site:s{n},1,gauge" for n in range(40)
            for t in ("2026-07-01 00:00", "2026-10-08 00:00")]
    r = ask(metrics="\n".join(["time,metric,tags,value,kind", *rows]))
    assert r.status_code == 422 and "one row a minute" in r.json()["detail"]


def test_a_file_with_very_many_monitors_is_refused():
    r = ask(terraform="".join(f'resource "datadog_monitor" "m{n}" {{\n}}\n' for n in range(41)))
    assert "40 monitors" in r.json()["services"][0]["blockers"][0]["text"]


def test_a_report_before_the_start_is_refused():
    r = ask(incidents=PACK["incidents"].replace("11:05", "09:05"))
    assert r.status_code == 422 and "reported" in r.json()["detail"]


def test_a_filter_on_one_resident_counts_as_resident_data():
    d = dataset([("err", {"service": "api", "resident_id": "R-1"}, flat(1440, 0), "count")], [incident(700, 760)])
    f = read(monitor_tf("sum(last_5m):sum:err{service:api,resident_id:R-1}.as_count() > 5", 5))
    assert "resident data" in {b["kind"] for b in replay_service("api", 1, f, d)["blockers"]}


def test_a_service_without_incidents_is_marked_as_unproven():
    d = dataset([("err", {"service": "api"}, flat(1440, 0), "count")])
    r = replay_service("api", 1, read(monitor_tf("sum(last_5m):sum:err{service:api}.as_count() > 5", 5)), d)
    assert r["ready"] and any("No incident" in n for n in r["notes"])


def test_a_dead_model_address_does_not_hold_the_visitor():
    # 10.255.255.1 swallows packets; a machine without a route refuses at once, which is as good.
    began = time.monotonic()
    with pytest.raises(Exception):  # noqa: B017
        Gateway("http://10.255.255.1:9")([])
    assert time.monotonic() - began < 8
