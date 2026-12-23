import io
import json
import zipfile

import pytest

from datakit import ask, ingest, notes, seed
from datakit.geo import to_lonlat
from datakit.models import Interval, Rejected, SourceFile

PROSPECTS = list(seed.PROSPECTS)


@pytest.fixture
def data(db):
    seed.reset()


def post(client, url, payload=None):
    return client.post(url, json.dumps(payload or {}), content_type="application/json")


def test_columns_and_units_are_mapped():
    assert ingest.map_column("depth from (ft)")["factor"] == 0.3048
    assert ingest.map_column("Copper ppm")["target"] == "cu_pct"
    assert ingest.map_column("Cu")["field"] == ""  # no unit, so it is not guessed
    assert ingest.map_column("sample no")["field"] == "sample_id"


def test_load_holds_each_faulty_row_with_its_reason(client, data):
    held = post(client, "/api/files/lab-b/load").json()["files"][1]["held"]
    reasons = " | ".join(r["reason"] for r in held)
    assert len(held) == 4
    for expected in ("not in the collar survey", "not a valid interval", "not physically plausible", "already loaded"):
        assert expected in reasons
    assert SourceFile.objects.get(slug="lab-b").rows_in == len(held) + Interval.objects.filter(source__slug="lab-b").count()


def test_loading_twice_changes_nothing(client, data):
    post(client, "/api/files/lab-b/load")
    count = Interval.objects.count()
    post(client, "/api/files/lab-b/load")
    assert Interval.objects.count() == count and Rejected.objects.count() == 4


def test_fixing_a_row_reruns_the_checks_and_records_the_change(client, data):
    post(client, "/api/files/lab-b/load")
    row = Rejected.objects.get(reason__contains="collar survey")
    still = post(client, f"/api/held/{row.pk}/fix", {"values": {"hole": "KD099"}}).json()
    assert "KD099" in still["reason"]
    assert post(client, f"/api/held/{row.pk}/fix", {"values": {"hole": "KD019"}}).json()["reason"] == ""
    assert "Corrected by hand" in Interval.objects.get(sample_id=row.raw["sample no"]).flags


def test_datakit_filters_and_reports_what_is_missing(client, data):
    info = client.get("/api/datakit?element=cu&min_pct=1&prospect=North Ridge").json()
    assert info["intervals"] > 0 and all(r["cu_pct"] >= 1 for r in info["rows"])
    assert info["waiting_files"] == ["lab_b_results.csv"]
    assert client.get("/api/datakit?element=au").status_code == 422
    assert client.get("/api/datakit?min_pct=nan").status_code == 422


def test_download_holds_data_provenance_and_geojson(client, data):
    with zipfile.ZipFile(io.BytesIO(client.get("/api/datakit.zip?element=cu&min_pct=0.5").content)) as z:
        assert set(z.namelist()) == {"README.md", "intervals.csv", "collars.csv", "holes.geojson"}
        assert "lab_a_assays.csv" in z.read("intervals.csv").decode()
        lon, lat = json.loads(z.read("holes.geojson"))["features"][0]["geometry"]["coordinates"]
        assert 27 < lon < 27.3 and -13 < lat < -12


def test_utm_origin_is_equator_on_the_central_meridian():
    assert to_lonlat(500_000, 10_000_000) == (27.0, 0.0)


def test_rules_read_grade_depth_and_place():
    spec = ask.rules("Cobalt above 500 ppm at Mill Creek below 100 m", PROSPECTS)
    assert spec == {"element": "co", "prospect": "Mill Creek", "min_pct": 0.05, "min_depth": 100.0}
    assert ask.rules("copper over 1% shallower than 150 m", PROSPECTS)["max_depth"] == 150


@pytest.mark.parametrize("reply", [
    '{"element": "cu", "min_pct": 3}',
    '{"element": "cu"}',
    '{"element": "cu", "min_pct": 1, "prospect": "Elsewhere"}',
    "no idea",
])
def test_a_wrong_model_answer_falls_back_to_rules(reply):
    out = ask.ask("copper above 1%", PROSPECTS, chat=lambda *a: (reply, "model"))
    assert out["read_by"] == "built-in rules" and out["spec"]["min_pct"] == 1


def test_a_checked_model_answer_is_used():
    out = ask.ask("copper above 1%", PROSPECTS, chat=lambda *a: ('{"element":"cu","min_pct":1,"min_depth":0}', "model"))
    assert out["read_by"] == "model"


def test_note_search_ties_minerals_to_the_element():
    hits = notes.search("where did we see copper", [n[2] for n in seed.NOTES])
    assert hits and all({"chalcopyrite", "bornite", "chalcocite", "malachite"} & set(h[2]) for h in hits)
