import io
import zipfile
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi.testclient import TestClient

from rehearsal import cluster, main


@pytest.fixture(scope="module")
def web():
    with TestClient(main.app) as c:
        yield c


def test_guided_path_of_the_readme(web):
    """Rehearse the release, Use the first fix for all 6, Rehearse again, Download the runbook, It went in last night."""
    plan = web.get("/api/start").json()["plan"]
    first = web.post("/api/rehearse", json=plan).json()
    wrong = [f for f in first["findings"] if f["level"] == "wrong"]
    assert (len(wrong), sum(f["seen"] for f in wrong), len(first["findings"])) == (5, 1, 6)
    assert web.post("/api/runbook", json={"plan": plan, "proof": first["proof"]}).status_code == 409
    patches = [f["fixes"][0]["patch"] for f in first["findings"]]
    plan = web.post("/api/fix", json={"plan": plan, "patches": patches}).json()
    assert '"LobMaxSize": 64' in plan["settings"] and "payment[_]plans" in plan["mappings"]
    second = web.post("/api/rehearse", json=plan).json()
    assert second["ok"]
    r = web.post("/api/runbook", json={"plan": plan, "queries": second["queries"], "proof": second["proof"]})
    assert r.headers["cache-control"] == "private, no-store" and r.headers["content-disposition"].endswith('.zip"')
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert set(z.namelist()) == {"runbook.md", "release.sql", "table-mappings.json", "task-settings.json",
                                     "endpoint-settings.json", "reporting-before.sql", "reporting-after.sql", "way-back.sql"}
        text = z.read("runbook.md").decode()
        assert z.read("reporting-before.sql").decode() == plan["before_sql"] == "DROP VIEW back_wages_owed;\n"
    order = [text.index(x) for x in ("stop-replication-task", "modify-replication-task", "reporting-before.sql\n",
                                     "-f release.sql", "resume-processing", "reporting-after.sql\n")]
    assert order == sorted(order)
    changed = plan | {"release": plan["release"] + "DROP TABLE case_notes;"}
    r = web.post("/api/runbook", json={"plan": changed, "queries": second["queries"], "proof": second["proof"]})
    assert r.status_code == 409


def test_bad_input_gets_words_and_no_server_error(web):
    plan = web.get("/api/start").json()["plan"]
    for change, words in (({"release": ""}, "empty"), ({"release": "SELECT 1"}, "not run here"), ({"mappings": "{"}, "JSON"),
                          ({"reload": ["a; b"]}, "pattern"), ({"mode": "x"}, "mode"),
                          ({"release": "x" * 40_001}, "longer than 40,000"), ({"release": "\x00"}, "character")):
        r = web.post("/api/rehearse", json=plan | change)
        assert r.status_code == 422 and words in r.json()["detail"], change
    assert web.post("/api/rehearse", content="x" * 400_001).status_code == 413


def test_two_visitors_at_once_do_not_see_each_other(web):
    plan = web.get("/api/start").json()["plan"]
    own = [plan | {"release": f"CREATE TABLE case_v{i} (id int PRIMARY KEY);"} for i in range(5)]
    with ThreadPoolExecutor(5) as pool:
        got = list(pool.map(lambda p: web.post("/api/rehearse", json=p), own))
    for i, r in enumerate(got):
        assert [t["name"] for t in r.json()["tables"]][-1] == f"case_v{i}" and r.json()["ok"]


def test_a_lost_database_is_a_424(web, monkeypatch):
    def gone(*_, **__):
        raise psycopg.OperationalError("no server")

    plan = web.get("/api/start").json()["plan"]
    monkeypatch.setattr(cluster, "connect", gone)
    r = web.post("/api/rehearse", json=plan)
    assert r.status_code == 424 and "Your files are kept" in r.json()["detail"]
