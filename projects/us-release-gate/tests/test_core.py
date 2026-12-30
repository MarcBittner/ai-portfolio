from datetime import date

import pytest
from fastapi.testclient import TestClient

from usgate.api import app
from usgate.engine import check

TODAY = date(2027, 1, 4)


def fix_all(site, changes=()):
    changes = list(changes)
    for _ in range(5):
        out = check(site, changes, TODAY)
        for f in out["blocks"] + out["warnings"]:
            extra = {"owner": "A. Example", "due": "2027-01-20"} if f["fix"]["op"] == "plan_risk" else {}
            changes.append({**f["fix"], **extra})
        if not out["blocks"] and not out["warnings"]:
            return out, changes
    raise AssertionError("fixes never clear the findings")


@pytest.mark.parametrize("site", ["coast", "onprem"])
def test_blocked_until_every_fix_is_made(site):
    assert check(site, today=TODAY)["verdict"] == "Not ready"
    out, _ = fix_all(site)
    assert out["verdict"] == "Ready with conditions"
    assert out["planned"] and f"Conditions: {len(out['planned'])}" in out["record"]


def test_us_technical_data_leaving_blocks_the_release():
    _, changes = fix_all("coast")
    open_again = [c for c in changes if not (c["op"] == "keep_home" and c["id"] == "telemetry")]
    out = check("coast", open_again, TODAY)
    assert out["verdict"] == "Not ready"
    assert [b["fix"]["id"] for b in out["blocks"]] == ["telemetry"]


def test_a_new_global_version_makes_units_and_evidence_stale():
    _, changes = fix_all("coast")
    out = check("coast", changes + [{"op": "take_release", "id": "autopilot"}], TODAY)
    assert out["verdict"] == "Not ready"
    assert {b["area"] for b in out["blocks"]} == {"Version control", "Evidence"}


@pytest.mark.parametrize(
    "change,field",
    [
        ({"op": "plan_risk", "id": "R-7", "due": "2027-01-20"}, "owner:"),
        ({"op": "plan_risk", "id": "R-7", "owner": "A", "due": "soon"}, "due:"),
        ({"op": "plan_risk", "id": "R-7", "owner": "A", "due": "2028-01-01"}, "due:"),
        ({"op": "keep_home", "id": "nope"}, "id:"),
        ({"op": "drop"}, "op:"),
    ],
)
def test_a_wrong_change_names_the_field(change, field):
    with pytest.raises(ValueError, match=f"^{field}"):
        check("coast", [change], TODAY)


def test_api_answers_and_keeps_nothing_between_visitors():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert "US release gate" in c.get("/").text
    fixed = c.post("/api/check", json={"changes": [{"op": "keep_home", "id": "telemetry"}]}).json()
    fresh = c.post("/api/check", json={}).json()
    assert len(fresh["blocks"]) == len(fixed["blocks"]) + 1
    assert c.post("/api/check", json={"site": "moon"}).status_code == 422
    assert c.post("/api/check", json={"changes": [{}] * 61}).status_code == 422
