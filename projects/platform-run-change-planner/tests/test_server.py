import importlib

import pytest
from fastapi.testclient import TestClient

from runchange import main


@pytest.fixture
def web(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>planner</h1>")
    (tmp_path / "assets" / "app.js").write_text("1")
    (tmp_path / "export.csv").write_text("a,b")
    monkeypatch.setenv("WEB_DIST", str(tmp_path))
    return TestClient(importlib.reload(main).app)


def test_health(web):
    assert web.get("/health").json() == {"ok": True}


def test_the_page_is_checked_for_a_new_version_on_each_visit(web):
    r = web.get("/")
    assert r.text == "<h1>planner</h1>" and r.headers["cache-control"] == "no-cache"
    assert "cache-control" not in web.get("/assets/app.js").headers


@pytest.mark.parametrize("path,status", [("/export.csv", 200), ("/a.csv", 404), ("/a.xlsx", 404), ("/a.pdf", 404),
                                         ("/a.zip", 404), ("/a.png", 404)])
def test_a_download_address_is_kept_by_nobody(web, path, status):
    r = web.get(path)
    assert (r.status_code, r.headers["cache-control"]) == (status, "private, no-store")


def test_a_wrong_address_leads_to_the_planner(web):
    r = web.get("/somewhere", follow_redirects=False)
    assert (r.status_code, r.headers["location"]) == (307, "/")
    assert web.get("/assets/old.js").status_code == 404
