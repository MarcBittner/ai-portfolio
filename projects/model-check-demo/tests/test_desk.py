from decimal import ROUND_HALF_UP, Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from modelcheck import data, model, report
from modelcheck.api import app


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def get(client, **params):
    return client.get("/api/report", params=params).json()


def test_figures_are_the_real_arithmetic_on_the_shown_points(client):
    d = get(client, project="a", version="v2")
    errors = [abs(p["predicted"] - p["measured"]) for p in d["points"]]
    assert d["overall"]["mean_error"] == pytest.approx(np.mean(errors), abs=0.002)
    assert d["overall"]["inside"] == sum(p["low"] <= p["measured"] <= p["high"] for p in d["points"])
    assert sum(g["n"] for g in d["groups"]) == d["overall"]["n"] == len(d["points"])


@pytest.mark.parametrize("project", data.PROJECTS)
def test_three_faults_are_found_and_kept_out(client, project):
    d = get(client, project=project)
    counts = {k: sum(r["reason"] == k for r in d["left_out"]) for k in ("duplicate", "different unit", "missing measurement")}
    assert counts == {"duplicate": 4, "different unit": 3, "missing measurement": 3}
    assert len({p["item"] for p in d["points"]}) == len(d["points"])
    assert max(p["measured"] for p in d["points"]) < 50


def test_putting_a_row_back_changes_the_figures(client):
    before = get(client, project="a", version="v2")
    row = next(r for r in before["left_out"] if r["reason"] == "different unit")
    after = get(client, project="a", version="v2", include=str(row["row"]))
    assert after["overall"]["n"] == before["overall"]["n"] + 1
    assert after["overall"]["mean_error"] > 10 * before["overall"]["mean_error"]


def test_a_row_without_a_measurement_cannot_be_put_back(client):
    before = get(client, project="a")
    row = next(r for r in before["left_out"] if r["reason"] == "missing measurement")
    assert get(client, project="a", include=str(row["row"]))["overall"] == before["overall"]


def test_one_visitors_choice_does_not_reach_another(client):
    other = TestClient(app)
    before = get(other, project="b")
    get(client, project="b", include=",".join(str(r["row"]) for r in before["left_out"]))
    assert get(other, project="b") == before


def test_range_verdict_follows_the_share_inside():
    assert report.verdict(48, 60) == "holds"
    assert report.verdict(30, 60) == "too narrow"
    assert report.verdict(60, 60) == "too wide"


def test_versions_differ_and_the_new_group_is_harder(client):
    by_version = {v: get(client, project="a", version=v) for v in model.VERSIONS}
    assert len({d["overall"]["mean_error"] for d in by_version.values()}) == 3
    groups = {g["group"]: g for g in by_version["v2"]["groups"]}
    assert groups["Group 4"]["past_items"] == 0
    assert groups["Group 4"]["mean_error"] > 2 * groups["Group 1"]["mean_error"]


def test_summary_is_a_download_made_from_this_runs_numbers(client):
    d = get(client, project="c", version="v1")
    r = client.get("/api/summary?project=c&version=v1")
    assert "attachment" in r.headers["content-disposition"]
    o = d["overall"]
    assert f"compared {o['n']} predictions" in r.text
    assert f"off by {o['mean_error']:.2f} units" in r.text
    assert f"{o['inside']} of {o['n']}" in r.text


def test_bad_input_is_refused(client):
    assert client.get("/api/report?project=z").status_code == 422
    assert client.get("/api/report?include=1,x").status_code == 422
    assert client.get("/health").json() == {"status": "ok"}


def half_up(value, step="1"):
    return str(Decimal(str(value)).quantize(Decimal(step), ROUND_HALF_UP))


@pytest.mark.parametrize("version", model.VERSIONS)
@pytest.mark.parametrize("project", data.PROJECTS)
def test_page_and_summary_round_every_figure_alike(client, project, version):
    d = get(client, project=project, version=version)
    text = client.get(f"/api/summary?project={project}&version={version}").text
    o, b = d["overall"], d["benchmark"]
    worst = max(d["groups"], key=lambda g: g["mean_error"])

    def pct(x):
        return x.get("covered_text") or half_up(Decimal(x["inside"] * 100) / x.get("n", o["n"]))

    def err(x, key="mean_error"):
        return x.get(key + "_text") or half_up(x[key], "0.01")

    assert f"({pct(o)} percent) fell inside" in text
    assert f"and {pct(b)} percent fall inside" in text
    assert f"off by {err(o)} units" in text
    assert f"would be off by {err(o, 'baseline_error')}," in text
    assert f"{worst['group']}: {err(worst)} units" in text
    assert f"average error is {err(b)} units" in text
    for x in (o, b):
        assert pct(x) == half_up(Decimal(x["inside"] * 100) / x["n"])
