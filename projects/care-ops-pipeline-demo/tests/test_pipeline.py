import copy

from fastapi.testclient import TestClient

from pipeline.api import app
from pipeline.samples import SAMPLES

client = TestClient(app)


def item(i, **changes):
    o = copy.deepcopy(next(x for x in SAMPLES if x["id"] == i))
    o.update(changes)
    return o


def test_resident_data_cannot_reach_a_pilot_without_signoff():
    r = client.post("/api/advance", json=item("shift-notes"))
    assert r.status_code == 409 and "sign-off" in r.json()["detail"][0]
    assert client.post("/api/advance", json=item("shift-notes", privacy_signoff=True)).json() == {"stage": "Pilot"}


def test_credentials_stay_blocked_even_when_signed_off():
    r = client.post("/api/advance", json=item("portal", privacy_signoff=True))
    assert r.status_code == 409 and "credentials" in r.json()["detail"][0]


def test_fast_pilot_that_few_people_use_is_not_scaled():
    o = item("applicants", stage="Validate")
    r = client.post("/api/advance", json=o)
    assert r.status_code == 409 and "extend" in r.json()["detail"][0]
    o["pilot"]["weekly_users"] = 5
    assert client.post("/api/advance", json=o).json() == {"stage": "Scale"}


def test_more_errors_stops_the_pilot():
    o = item("invoices")
    o["pilot"]["errors_after"] = 9
    assert client.post("/api/rank", json={"items": [o]}).json()[0]["pilot"]["verdict"] == "stop"


def test_hours_saved_and_blocked_item_ranks_last():
    rows = client.post("/api/rank", json={"items": SAMPLES}).json()
    assert rows[-1]["id"] == "portal"
    invoices = next(r for r in rows if r["id"] == "invoices")
    # (5*0.8 + 3*0.5) * 140 / 60
    assert invoices["score"]["hours_saved_per_week"] == 12.8


def test_wrong_input_names_the_field():
    r = client.post("/api/advance", json=item("invoices", runs_per_week=0))
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "runs_per_week"
