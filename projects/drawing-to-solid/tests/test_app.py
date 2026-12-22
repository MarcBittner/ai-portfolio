import io
from collections import Counter

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from drawing_to_solid import drawings, release, solid
from drawing_to_solid.api import app, registry

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    registry.reset()


def part(**extra):
    holes = [{"x": 15, "y": 15, "diameter": 8}, {"x": 15, "y": 45, "diameter": 8}, {"x": 60, "y": 30, "diameter": 14}]
    return {"width": 100, "height": 60, "thickness": 6, "holes": holes} | extra


def test_mesh_is_watertight_and_matches_the_analytic_volume():
    p = solid.Part(**part())
    tris = solid.mesh(p)
    edges = Counter()
    for a, b, c in tris:
        for u, v in ((a, b), (b, c), (c, a)):
            edges[(u, v)] += 1
    assert all(n == 1 and edges[(v, u)] == 1 for (u, v), n in edges.items())
    signed = sum(np.dot(a, np.cross(b, c)) for a, b, c in tris) / 6
    assert signed == pytest.approx(solid.volume(p), rel=1e-4)


def test_promotion_needs_a_passing_check():
    assert client.post("/api/releases/v2/promote").status_code == 409
    assert client.post("/api/releases/v1/check").json()["passed"] is False
    assert client.post("/api/releases/v1/promote").status_code == 409
    assert client.post("/api/releases/v2/check").json()["passed"] is True
    assert client.post("/api/releases/v2/promote").json()["active"] == "v2"
    assert client.post("/api/releases/rollback").json()["active"] == "v1"
    assert client.post("/api/releases/rollback").status_code == 409


def test_the_old_model_misreads_the_scan_and_the_new_one_does_not():
    d = drawings.samples()["scanned-cover"]
    counts = {v: len(release.read_holes(v, d.image)) for v in ("v1", "v2")}
    assert counts["v1"] > len(d.holes)
    assert counts["v2"] == len(d.holes)


def test_build_recovers_dimensions_in_millimetres():
    d = drawings.samples()["motor-plate"]
    body = client.post("/api/build", json={"sample": "motor-plate"}).json()
    scale = d.plate_width_mm / (d.box[2] - d.box[0])
    assert len(body["part"]["holes"]) == len(d.holes)
    for truth in d.holes:
        x, y = (truth.x - d.box[0]) * scale, (d.box[3] - truth.y) * scale
        hole = min(body["part"]["holes"], key=lambda h: (h["x"] - x) ** 2 + (h["y"] - y) ** 2)
        assert hole["x"] == pytest.approx(x, abs=1) and hole["y"] == pytest.approx(y, abs=1)
        assert hole["diameter"] == pytest.approx(truth.r * 2 * scale, abs=0.8)


def test_edits_rebuild_and_export():
    assert client.post("/api/model", json=part()).json()["volume_cm3"] > 0
    overlap = client.post("/api/model", json=part(holes=[{"x": 30, "y": 30, "diameter": 20}] * 2))
    assert overlap.status_code == 422
    assert client.post("/api/model", json=part(holes=[{"x": 2, "y": 30, "diameter": 8}])).status_code == 422
    scad = client.post("/api/export/scad", json=part()).text
    assert "[60.00, 30.00, 14.00]" in scad and "difference()" in scad
    assert client.post("/api/export/stl", json=part()).text.startswith("solid part")


def test_uploaded_png_is_read_and_junk_is_refused():
    d = drawings.samples()["motor-plate"]
    buf = io.BytesIO()
    Image.fromarray((255 - d.image * 255).astype(np.uint8)).save(buf, "PNG")
    ok = client.post("/api/upload?width_mm=130&thickness_mm=8", content=buf.getvalue())
    assert ok.status_code == 200 and len(ok.json()["part"]["holes"]) == 5
    assert client.post("/api/upload?width_mm=130&thickness_mm=8", content=b"nope").status_code == 422
