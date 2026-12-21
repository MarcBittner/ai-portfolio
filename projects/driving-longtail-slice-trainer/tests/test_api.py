from fastapi.testclient import TestClient

from ltslice.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json() == {"ok": True}
    assert "slice" in c.get("/").text.lower()


def test_compare_and_failures():
    r = c.get("/api/compare/baseline").json()
    assert r["ship"] is False and len(r["gate"]) == 4
    f = c.get("/api/failures/baseline/car_cut_in").json()["failures"]
    assert f and {"scene", "truth", "model"} <= set(f[0])


def test_unknown_names_404():
    assert c.get("/api/compare/nope").status_code == 404
    assert c.get("/api/failures/baseline/nope").status_code == 404
