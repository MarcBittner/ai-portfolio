from fastapi.testclient import TestClient

from rolldesk.api import app
from rolldesk.data import SAMPLE_AGS
from rolldesk.engine import check_import, customer_note, portfolio

c = TestClient(app)


def test_portfolio_ranks_red_first_and_flags_scope():
    p = portfolio()
    assert p["count"] == 4
    assert p["implementations"][0]["status"] == "red"
    dot = next(i for i in p["implementations"] if i["id"] == "dot-enterprise")
    assert dot["scope_additions"] == ["district roll-up report", "SSO"]
    assert dot["overdue"][0]["name"].startswith("Lab modules")


def test_on_track_implementation_is_green():
    p = portfolio()
    hc = next(i for i in p["implementations"] if i["id"] == "dot-hypercare")
    assert hc["status"] == "green"
    assert hc["overdue"] == []


def test_sample_ags_catches_planted_faults():
    r = check_import(SAMPLE_AGS)
    kinds = " | ".join(i["problem"] for i in r["issues"])
    assert not r["ready_to_import"]
    assert "more than once" in kinds
    assert "ends above" in kinds
    assert "not listed" in kinds
    assert "GRAV" in kinds
    assert "Final depth is empty" in kinds


def test_clean_csv_is_safe():
    csv_text = "hole_id,final_depth_m,from_m,to_m,soil_code\nBH1,5,0,2,CLAY\nBH1,5,2,5,SAND\n"
    r = check_import(csv_text, "csv")
    assert r["ready_to_import"] and r["boreholes"] == 1 and r["layers"] == 2


def test_note_mentions_next_step_and_blocker():
    n = customer_note("consultancy-ags")["note"]
    assert "Next step" in n and "leave" in n


def test_api_endpoints():
    assert c.get("/health").status_code == 200
    assert c.get("/api/note/nope").status_code == 404
    s = c.get("/api/sample-import").json()
    assert c.post("/api/import-check", json=s).json()["errors"] == 2
    assert c.post("/api/import-check", json={"text": "x", "format": "xml"}).status_code == 422
    assert "Implementation" in c.get("/").text
