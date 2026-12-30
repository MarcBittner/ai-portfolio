import pytest
from fastapi.testclient import TestClient

from kvreplay.api import app

client = TestClient(app)


def test_replay_of_the_sample():
    out = client.post("/api/replay", json={}).json()
    assert [s["key"] for s in out["setups"]] == ["none", "hbm", "dram", "bounce", "gds"]
    assert str(out["slowest"]["gds"][0]) in out["details"]["gds"]


@pytest.mark.parametrize("body,field", [({"hbm_gb": -1}, "hbm_gb"), ({"speed": None}, "speed"), ({"link": []}, "link"), ({"trace": "1,a"}, "line 1"), ([], "body")])
def test_wrong_input_names_the_field(body, field):
    res = client.post("/api/replay", json=body)
    assert res.status_code == 422 and field in res.json()["detail"]
