import json
import random
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from math import sqrt
from statistics import mean, variance

import pytest

from trialplan.app import Handler
from trialplan.design import FIELDS, Invalid, mdes, parse, plan, schools_needed, t_quantile


def settings(**changes):
    return parse(changes)


def test_t_quantile_matches_tables():
    assert t_quantile(0.975, 10) == pytest.approx(2.2281, abs=1e-4)
    assert t_quantile(0.975, 38) == pytest.approx(2.0244, abs=1e-4)
    assert t_quantile(0.8, 5) == pytest.approx(0.9195, abs=1e-4)


def test_school_design_has_the_power_it_claims_in_simulation():
    s = settings(schools=24, r2_school=0, r2_class=0, r2_student=0, attrition=0)
    effect = mdes("schools", s)
    rng = random.Random(7)
    j, n, half = s["classrooms"], s["students"], s["schools"] // 2
    spread = sqrt(s["icc_school"] + s["icc_class"] / j + (1 - s["icc_school"] - s["icc_class"]) / (j * n))
    critical = t_quantile(0.975, s["schools"] - 2)
    found = 0
    for _ in range(4000):
        treated = [effect + rng.gauss(0, spread) for _ in range(half)]
        control = [rng.gauss(0, spread) for _ in range(half)]
        se = sqrt((variance(treated) + variance(control)) / half)
        found += abs(mean(treated) - mean(control)) / se > critical
    assert found / 4000 == pytest.approx(0.8, abs=0.03)


def test_classroom_design_has_the_power_it_claims_in_simulation():
    s = settings(schools=20, r2_class=0, r2_student=0, attrition=0)
    effect = mdes("classrooms", s)
    rng = random.Random(11)
    k, j, n = s["schools"], s["classrooms"], s["students"]
    within = 4 * s["icc_class"] / j + 4 * (1 - s["icc_school"] - s["icc_class"]) / (j * n)
    spread = sqrt(s["icc_school"] * s["effect_spread"] + within)
    critical = t_quantile(0.975, k - 1)
    found = 0
    for _ in range(4000):
        gaps = [effect + rng.gauss(0, spread) for _ in range(k)]
        found += abs(mean(gaps)) / sqrt(variance(gaps) / k) > critical
    assert found / 4000 == pytest.approx(0.8, abs=0.03)


def test_schools_needed_is_the_first_count_that_reaches_the_effect():
    s = settings()
    for design in ("schools", "classrooms", "students"):
        k = schools_needed(design, s, 0.15)
        assert mdes(design, s, schools=k) <= 0.15
        fewer = mdes(design, s, schools=k - 1)
        assert fewer is None or fewer > 0.15


def test_use_gap_subgroup_and_versions_cost_precision():
    rows = plan({})["rows"]
    for row in rows:
        assert row["effect_per_user"] == pytest.approx(row["mdes"] / row["use_gap"])
        assert row["mdes_subgroup"] > row["mdes"]
        assert row["mdes_per_version"] > row["mdes"]


def test_spillover_can_change_which_design_needs_fewest_schools():
    assert plan({})["fewest_schools"] == "classrooms"
    assert plan({"spill_students": 0.7, "spill_classrooms": 0.7})["fewest_schools"] == "schools"


def test_too_few_schools_per_version_is_not_estimable():
    assert plan({"schools": 8, "versions": 8})["rows"][0]["mdes_per_version"] is None


@pytest.mark.parametrize(
    "bad, field",
    [
        ({"schools": 3}, "schools"),
        ({"schools": 10.5}, "schools"),
        ({"students": "22"}, "students"),
        ({"takeup": None}, "takeup"),
        ({"takeup": float("nan")}, "takeup"),
        ({"takeup": 0.2}, "spill_students"),
        ({"icc_school": 0.6, "icc_class": 0.4}, "icc_class"),
    ],
)
def test_bad_input_names_the_field(bad, field):
    with pytest.raises(Invalid) as error:
        plan(bad)
    assert error.value.field == field


@pytest.fixture()
def call():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def run(method, path, body=None):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        connection.request(method, path, body)
        answer = connection.getresponse()
        data = answer.read()
        connection.close()
        return answer.status, data

    yield run
    server.shutdown()
    server.server_close()


def test_compare_over_http(call):
    status, data = call("POST", "/api/plan", json.dumps({"schools": 60}))
    out = json.loads(data)
    assert status == 200 and out["settings"]["schools"] == 60
    assert [r["design"] for r in out["rows"]] == ["schools", "classrooms", "students"]
    assert set(json.loads(call("GET", "/api/defaults")[1])) == set(FIELDS)
    assert b"School AI trial planner" in call("GET", "/")[1]


@pytest.mark.parametrize("body", ["not json", "[1]", "x" * 5000, "[" * 3999])
def test_bad_requests_are_refused_in_one_shape(call, body):
    status, data = call("POST", "/api/plan", body)
    assert status == 400 and set(json.loads(data)) == {"error", "field"}


def test_files_outside_the_page_are_not_served(call):
    assert call("GET", "/../design.py")[0] == 404
