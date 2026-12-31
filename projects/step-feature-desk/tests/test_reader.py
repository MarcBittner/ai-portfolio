from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.analyze import analyze
from app.main import app
from app.parts import SAMPLES, PartError, step_text

client = TestClient(app)
PLATE = {**SAMPLES["plate"]}


def rules(result):
    return {f["rule"] for f in result["findings"]}


def holes(result):
    return [f for f in result["features"] if f["type"] == "hole"]


@pytest.mark.parametrize("key", SAMPLES)
def test_sample_part_is_a_closed_solid_with_every_face_read(key):
    text = step_text(SAMPLES[key])
    result = analyze(text)
    assert result["closed"] and not result["unread"] and result["thickness_complete"]
    assert result["size"] == [SAMPLES[key][k] for k in ("length", "width", "height")]
    ids = {f["id"] for f in result["faces"]}
    for item in result["features"] + result["findings"] + result["measures"]:
        assert item["faces"] and set(item["faces"]) <= ids


def test_plate_measures_and_passes():
    result = analyze(step_text(PLATE))
    assert not result["findings"]
    assert sorted((h["diameter"], h["depth"], h["through"]) for h in holes(result)) == [
        (6.6, 15, True)] * 4 + [(16, 9, True)]
    pocket = next(f for f in result["features"] if f["type"] == "pocket")
    assert (pocket["length"], pocket["width"], pocket["depth"], pocket["corner_radius"]) == (70, 44, 6, 5)


def test_volume_matches_the_arithmetic():
    result = analyze(step_text({**PLATE, "corner_radius": 0, "hole_dia": 0, "centre_dia": 0}))
    assert result["volume_mm3"] == pytest.approx(120 * 80 * 15 - 70 * 44 * 6)


@pytest.mark.parametrize("change,rule", [
    ({"pocket_length": 117.6, "hole_dia": 0, "centre_dia": 0}, "wall"),
    ({"pocket_depth": 14, "centre_dia": 0}, "wall"),
    ({"hole_inset": 4}, "wall"),
    ({"corner_radius": 0}, "sharp"),
    ({"corner_radius": 1, "pocket_depth": 8}, "deep_pocket"),
    ({"hole_dia": 3}, "deep_hole"),
    ({"hole_dia": 6.35}, "drill"),
    ({"hole_dia": 1.5}, "small_hole"),
])
def test_one_change_raises_its_rule(change, rule):
    assert rule in rules(analyze(step_text({**PLATE, **change})))


def test_thin_wall_names_the_thickness():
    result = analyze(step_text({**PLATE, "hole_inset": 4}))
    wall = next(f for f in result["findings"] if f["rule"] == "wall")
    assert wall["value"] == pytest.approx(0.7)


def test_blind_hole_has_its_own_depth():
    result = analyze(step_text({**PLATE, "hole_depth": 7}))
    assert [(h["depth"], h["through"]) for h in holes(result) if h["diameter"] == 6.6] == [(7, False)] * 4


def test_a_file_written_by_another_cad_kernel():
    """occ_part.step: exported by OpenCascade, a 50 x 30 x 8 plate with a boss, a through and a blind hole."""
    result = analyze((Path(__file__).parent / "occ_part.step").read_text())
    assert result["closed"] and result["size"] == [50, 30, 12]
    assert sorted((h["diameter"], h["depth"], h["through"]) for h in holes(result)) == [(4, 5, False), (6, 8, True)]
    assert next(f for f in result["features"] if f["type"] == "boss")["diameter"] == 12
    assert result["volume_mm3"] == pytest.approx(12163.4, rel=0.001)


def test_an_unsupported_surface_is_reported_and_not_guessed():
    text = step_text(PLATE).replace("CYLINDRICAL_SURFACE('',", "TOROIDAL_SURFACE('',", 1)
    result = analyze(text)
    assert result["unread"][0]["surface"] == "toroidal surface"
    assert result["volume_mm3"] is None


def test_bad_dimensions_name_the_field():
    with pytest.raises(PartError, match="hole_inset"):
        step_text({**PLATE, "hole_inset": 60})


def test_api_reads_a_sample_and_an_uploaded_file():
    first = client.post("/api/analyze", json={"params": PLATE}).json()
    assert "PROCESS PLAN" in first["record"] and first["drawing"].startswith("<svg")
    again = client.post("/api/analyze", json={"step": first["step"]}).json()
    assert again["record"] == first["record"]


@pytest.mark.parametrize("body,status", [
    (b"not json", 400), (b"[1]", 400), (b'{"step": "hello"}', 422), (b'{"params": 3}', 422),
    (b'{"step": 3}', 422), (b"x" * 460_000, 413),
    (b'{"step": "ISO-10303-21;DATA;#1=ADVANCED_FACE(\'\',(#9),#8,.T.);"}', 422),
])
def test_api_refuses_bad_input(body, status):
    response = client.post("/api/analyze", content=body)
    assert response.status_code == status and response.json()["error"]


def test_page_and_health():
    assert "Guided tour" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
