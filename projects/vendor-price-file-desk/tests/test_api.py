import csv
import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from pricefile import sample
from test_store import ANSWERS, Browser


@pytest.fixture
def browser(db) -> Browser:
    return Browser()


def test_health(browser):
    assert browser.http.get("/health").json() == {"status": "ok"}


def test_downloaded_sample_can_be_changed_and_checked(browser):
    r = browser.http.get("/api/files/rugs-october/download")
    assert r["Cache-Control"] == "private, no-store" and "attachment" in r["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(r.content.decode())))
    line = next(x for x in rows if x[0] == "KEL-1303")
    line[6] = "999.00"
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    up = browser.http.post("/api/read", {"file": SimpleUploadedFile("mine.csv", out.getvalue().encode())})
    d = browser.post("check", vendor="fennwick", grid=up.json()["grid"], answers=ANSWERS).json()
    assert next(x for x in d["rows"] if x["sku"] == "KEL-1303")["reason"] == "cost_move"


def test_pasted_rows(browser):
    got = browser.http.post("/api/read", {"text": "SKU\tWholesale\nOL11-BR\t70.00"}).json()
    d = browser.post("check", vendor="orsbeck", grid=got["grid"]).json()
    row = next(r for r in d["rows"] if r["sku"] == "OL11-BR")
    assert (row["cost"], d["summary"]["missing"]) == ("70.00", len(sample.vendors()["orsbeck"].products) - 1)


@pytest.mark.parametrize(("body", "says"), [
    ({"grid": []}, "empty"),
    ({"grid": [["a", "b"], ["x", "1"]]}, "SKU"),
    ({"file_id": "rugs-october", "answers": {"cost": "UPC"}}, "no column"),
    ({"file_id": "rugs-october", "typed": {"KEL-1303": "-4"}}, "between"),
    ({"file_id": "rugs-october", "typed": {"KEL-1303": "abc"}}, "decimal"),
    ({"file_id": "rugs-october", "move_limit": 0}, "greater"),
    ({"file_id": "rugs-october", "email": "x" * 7000}, "6000"),
    ({"grid": [["a"] * 80] * 3}, "columns"),
])
def test_wrong_input_says_what_is_wrong(browser, body, says):
    r = browser.post("check", vendor="fennwick", **body)
    assert r.status_code == 422 and says in r.json()["detail"]


def test_unknown_things_are_404(browser):
    assert browser.post("check", vendor="nobody", file_id="rugs-october").status_code == 404
    assert browser.post("check", vendor="orsbeck", file_id="rugs-october").status_code == 404
    assert browser.http.get("/api/files/nope/download").status_code == 404


def test_a_wrong_address_leads_back_to_the_desk(browser):
    for path in ("/nope", "/nope/deeper"):
        r = browser.http.get(path)
        assert r.status_code == 404 and '<a href="/">' in r.content.decode()


def test_a_made_up_claim_does_not_stop_a_collection(browser):
    claims = [{"collection": "Oriel", "quote": "Oriel is back-ordered until December, not discontinued."}]
    d = browser.post("check", **browser.october(claims=claims)).json()
    assert d["summary"]["stop"] == 0 and d["email"]["thrown"]


def test_email_without_a_model(browser, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = browser.post("email", vendor="fennwick", text=sample.EMAIL).json()
    assert d["source"] == "rules" and d["ended"] == ["Marlow", "Tessel"]


def test_every_held_row_has_a_question_for_the_vendor(browser):
    d = browser.post("check", **browser.october(answers=ANSWERS)).json()
    reasons = {r["reason"] for r in d["rows"] if r["state"] == "hold"}
    assert reasons == {"cost_move", "no_cost", "two_costs", "map_move", "sku_unclear"}
    held = [r for r in d["rows"] if r["state"] == "hold"]
    assert all(r["sku"] in d["ask_vendor"] for r in held)


def test_the_api_describes_itself(browser):
    paths = browser.http.get("/api/openapi.json").json()["paths"]
    assert {"/api/check", "/api/load", "/api/undo"} <= set(paths)


def test_five_thousand_rows_are_checked(browser):
    grid = [["SKU", "Wholesale"], *[[f"X{i}", "10.00"] for i in range(4998)], ["OL11-BR", "70.00"]]
    d = browser.post("check", vendor="orsbeck", grid=grid).json()
    assert d["summary"]["new"] == 4998
