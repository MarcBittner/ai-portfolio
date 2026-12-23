import json

import pytest

from cellfade.models import Finding
from cellfade.seed import load

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def sample():
    load()


def gql(client, query, **variables):
    r = client.post("/graphql", json.dumps({"query": query, "variables": variables}), content_type="application/json")
    return r.json()


def test_cells_report_knee_and_dropouts(client):
    data = gql(client, "{ cells { name kneeCycle dropoutCycles retentionPct } }")["data"]
    cells = {c["name"]: c for c in data["cells"]}
    assert cells["A-01"]["kneeCycle"] is None
    assert abs(cells["A-03"]["kneeCycle"] - 340) <= 15
    assert cells["B-02"]["dropoutCycles"] == [212, 388]
    assert cells["A-03"]["retentionPct"] < cells["A-01"]["retentionPct"]


def test_trace_window_returns_every_sample_when_zoomed_in(client):
    q = """query($s: Float, $e: Float) { trace(cell: "B-02", cycle: 212, start: $s, end: $e) {
        seconds samplesInWindow dipMv dipShownMv dipAtSeconds } }"""
    whole = gql(client, q)["data"]["trace"]
    assert whole["samplesInWindow"] > 80_000 and len(whole["seconds"]) <= 2000
    assert whole["dipMv"] > 300 and whole["dipShownMv"] == whole["dipMv"]
    at = whole["dipAtSeconds"]
    near = gql(client, q, s=at - 25, e=at + 25)["data"]["trace"]
    assert len(near["seconds"]) == near["samplesInWindow"] == 501


def test_every_nth_is_selectable_and_loses_the_dip(client):
    q = '{ trace(cell: "B-02", cycle: 212, method: EVERY_NTH) { dipMv dipShownMv } }'
    t = gql(client, q)["data"]["trace"]
    assert t["dipShownMv"] < 50 < 300 < t["dipMv"]


def test_save_finding_validates_and_stores(client):
    q = """mutation($c: Int!, $n: String!) { saveFinding(cell: "B-02", cycle: $c, note: $n) { finding { note } } }"""
    assert "errors" in gql(client, q, c=212, n=" ")
    assert "errors" in gql(client, q, c=9999, n="x")
    assert gql(client, q, c=212, n="Short dropout")["data"]["saveFinding"]["finding"]["note"] == "Short dropout"
    assert Finding.objects.count() == 1
    found = gql(client, "{ findings { cell cycleNumber } }")["data"]["findings"]
    assert found == [{"cell": "B-02", "cycleNumber": 212}]
