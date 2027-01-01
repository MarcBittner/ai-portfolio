import re

import pytest
from fastapi.testclient import TestClient

from sendcheck import api


@pytest.fixture
def app(db_path, monkeypatch):
    monkeypatch.setattr(api, "DB", db_path)
    api.reset_all()
    return api.app


def check(client, depth=4000):
    r = client.post("/api/check", json={"depth": depth})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_answer_moves_with_the_position(app):
    c = TestClient(app)
    first = check(c, 4000)
    assert first["answer"].startswith("Not yet")
    assert "missed too much" in first["answer"] and "2 documents hold legal advice" in first["answer"]
    assert first["before_after"] is None
    second = check(c, 6500)
    assert "missed too much" not in second["answer"]
    assert second["found"] > first["found"] and second["cost"] > first["cost"]
    assert second["before_after"].startswith("Before: about")
    assert check(c, 10_000)["cost"] > second["budget"]
    assert "passed" not in str(second).lower()


def test_download_waits_for_the_lawyer_and_visitors_do_not_meet(app):
    one, two = TestClient(app), TestClient(app)
    result = check(one, 6500)
    blocked = one.get("/api/production.zip?depth=6500")
    assert blocked.status_code == 409 and "4 documents" in blocked.json()["detail"]
    for i, h in enumerate(result["holds"]):
        body = {"depth": 6500, "family": h["family"], "action": "send" if i == 0 else "keep", "reason": "Reviewed."}
        after = one.post("/api/decide", json=body)
        assert after.status_code == 200, after.text
    assert after.json()["holds"] == [] and len(after.json()["record"]) == 4
    assert after.json()["record"][0]["name"] == "Miriam Castellan" and after.json()["record"][0]["time"]
    assert sum(p["count"] for p in after.json()["places"]) == 24_000
    assert one.get("/api/production.zip?depth=6500").status_code == 200
    assert len(check(two, 6500)["holds"]) == 4
    assert one.post("/api/reset").status_code == 200
    assert len(check(one, 6500)["holds"]) == 4


def test_bad_requests(app):
    c = TestClient(app)
    assert c.post("/api/check", json={"depth": 5}).status_code == 422
    assert c.post("/api/decide", json={"depth": 4000, "family": 1, "action": "send", "reason": ""}).status_code == 422
    long = {"depth": 4000, "family": 1, "action": "send", "reason": "x" * 201}
    assert c.post("/api/decide", json=long).status_code == 422
    free = {"depth": 4000, "family": 999_999, "action": "send", "reason": "no"}
    assert c.post("/api/decide", json=free).status_code == 409
    assert c.get("/api/place/nowhere?depth=4000").status_code == 404
    assert c.get("/api/file/999999").status_code == 404
    assert c.get("/health").json() == {"status": "ok"}
    assert "Check before sending" in c.get("/").text
    assert c.get("/static/app.js").status_code == 200


def test_places_and_files_open(app):
    c = TestClient(app)
    result = check(c, 4000)
    lost = c.get("/api/place/failed?depth=4000").json()
    assert lost["total"] == 37 and len(lost["files"]) == 37
    assert c.get(f"/api/file/{lost['files'][0]['fid']}").json()["note"]
    hold = next(h for h in result["holds"] if h["source"])
    pair = c.get(f"/api/hold/{hold['family']}?depth=4000").json()
    assert pair["compare"]["kept"] and pair["files"]


def test_no_control_hides_a_form_method_the_page_calls():
    html = (api.HERE / "static" / "index.html").read_text()
    form = html[html.index("<form") : html.index("</form>")]
    assert not re.findall(r'(?:id|name)="(?:reset|submit)"', form)


def test_skipping_a_tour_step_does_the_step():
    script = (api.HERE / "static" / "app.js").read_text()
    skip = script[script.index('$("tour-next").addEventListener'):script.index('$("form").addEventListener')]
    assert '4000' in skip and '6500' in skip and "requestSubmit()" in skip
    assert "Press Check before sending first." not in script
